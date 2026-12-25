# START_MODULE_CONTRACT: MOD-DESK-AWS
# PURPOSE: Provision and operate only a tagged account-owned desk stack through a replaceable AWS target.
# PRD_REF: docs/PRD.md#FAMILY-DESK
# INVARIANTS:
# - upload follows external 401 checks and a fresh comparison with the authorized local build [review: engine lead]
# - shared entry opens only after owner bytes are withdrawn and CDN invalidation completes [review: engine lead]
# - existing stacks must carry the exact project and family tags before any mutation [review: engine lead]
# - retrieved feedback is append-only, byte-preserving and never automatically accepted [review: engine lead]
# - the literal envelope arrives independently; each attached original must match its SHA-256 [review: engine lead]
# - failed provisioning retains recoverable credentials and diagnoses incomplete state before deployment use [review: engine lead]
# - cloud mutations share a crash-released family lock; login transitions resume from non-data state [review: engine lead]
# - personal uploads recheck the current stack and external gate after staging, immediately before sync [review: engine lead]
# - family publication closes guest generations whose exact scan dependencies have been withdrawn [review: engine lead]
# - a pending remote manifest forces an S3 inventory and CDN invalidation on retry [review: engine lead]
# - custom aliases are checked against ACM and Route 53 before stack mutation, and both viewer addresses are verified [review: engine lead]
# - a guest's deployed name cannot be removed or reassigned while its cut is open [review: N587]
# CHANGES_WITH:
# - MOD-DESK-AWS-TEMPLATE (logical outputs)
# - MOD-FAMILY-WRITER (secrets and feedback inbox)
# :END_MODULE_CONTRACT
import base64
import gzip
import hashlib
import json
import os
import re
import secrets as random_secrets
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from functools import wraps
from importlib.resources import files as package_files
from pathlib import Path
from tempfile import TemporaryDirectory

from familiar.instance.gate import boundary

from .model import publication, secret_path, secrets
from . import doors


def cloud_command(function):
    @wraps(function)
    def locked(instance, *args, **kwargs):
        from familiar.instance.writer import desk_cloud
        publication(instance)  # Refuse an unselected target before even creating a lock.
        command = 'desk ' + ('user ' + args[0].user_action if function.__name__ == 'execute'
                             else function.__name__.replace('_', '-'))
        with desk_cloud(instance, command):
            return function(instance, *args, **kwargs)
    return locked


def _aws(instance, *args, binary=False, missing=False, timeout=55, region=None):
    target = publication(instance)
    command = ['aws', '--no-cli-pager', '--region', region or target.get('region', 'eu-north-1')]
    if target.get('profile'):
        command += ['--profile', target['profile']]
    command += list(args)
    if not binary:
        command += ['--output', 'json']
    try:
        result = subprocess.run(command, check=False, capture_output=True, timeout=timeout,
                                env=os.environ | {'AWS_PAGER': '', 'AWS_CLI_AUTO_PROMPT': 'off',
                                                  'AWS_CLI_FILE_ENCODING': 'UTF-8',
                                                  'PYTHONIOENCODING': 'UTF-8', 'PYTHONUTF8': '1'})
    except subprocess.TimeoutExpired:
        raise RuntimeError(f'AWS {args[0]} {args[1]} timed out; rerun safely') from None
    except FileNotFoundError:
        raise RuntimeError('AWS CLI program "aws" was not found; install it and configure '
                           'an authorized profile, or use desk build and desk serve locally') from None
    if result.returncode:
        error = result.stderr.decode('utf-8', errors='replace')
        if 'profile' in error.lower() and ('could not be found' in error.lower()
                                          or 'does not exist' in error.lower()):
            raise RuntimeError('AWS profile was not found; configure the profile selected in '
                               'familiar.toml [publication] or choose an existing authorized profile')
        if 'Unable to locate credentials' in error:
            raise RuntimeError('AWS credentials are unavailable; authorize the selected AWS profile '
                               'before retrying desk provision')
        if missing and 'does not exist' in error and 'ValidationError' in error:
            return None
        if 'No updates are to be performed' in error:
            return {}
        code = re.search(r'\(([-A-Za-z0-9_.]+)\)', error)
        if missing and code and code[1] in {'404', 'NoSuchKey', 'NoSuchHostedZone',
                                            'NotFoundException', 'ResourceNotFoundException'}:
            return None
        raise RuntimeError(f'AWS {args[0]} {args[1]} failed: {code[1] if code else "see AWS session/permissions"}')
    return result.stdout if binary else json.loads(result.stdout or '{}')


def _target(instance):
    target = publication(instance)
    stack, family = target.get('stack', ''), target.get('family_tag', '')
    if not re.fullmatch(r'familiar-[a-z0-9-]{1,80}', stack):
        raise ValueError('publication.stack must be a dedicated familiar-* stack')
    if not re.fullmatch(r'[a-z0-9-]{1,40}', family):
        raise ValueError('publication.family_tag is required')
    if target.get('region', 'eu-north-1') != 'eu-north-1':
        raise ValueError('AWS desk currently requires eu-north-1')
    return stack, family


def _stack(instance):
    stack, family = _target(instance)
    result = _aws(instance, 'cloudformation', 'describe-stacks', '--stack-name', stack, missing=True)
    if result is None:
        return None
    value = result['Stacks'][0]
    tags = {t['Key']: t['Value'] for t in value.get('Tags', [])}
    if tags.get('project') != 'familiar' or tags.get('family') != family:
        raise ValueError('Refusing a stack without this desk ownership tag pair')
    return value


def _outputs(stack):
    return {row['OutputKey']: row['OutputValue'] for row in stack.get('Outputs', [])}


def _parameters(stack):
    return {row['ParameterKey']: row['ParameterValue'] for row in stack.get('Parameters', [])
            if 'ParameterValue' in row}


def _redirect_selected(instance):
    redirect = publication(instance).get('redirect_old_host', False)
    if type(redirect) is not bool or (redirect and not publication(instance).get('host')):
        raise ValueError('publication.redirect_old_host must be a boolean and requires publication.host when true')
    return redirect


def _domain_parameters(instance):
    config = publication(instance)
    keys = {'host': 'DeskHost', 'certificate_arn': 'CertificateArn', 'hosted_zone_id': 'HostedZoneId'}
    if not keys.keys() & config.keys():
        return []
    if any(not isinstance(config.get(key), str) or not config[key] for key in keys):
        raise ValueError('Set publication.host, publication.certificate_arn and publication.hosted_zone_id together')
    return [{'ParameterKey': parameter, 'ParameterValue': config[key]} for key, parameter in keys.items()]


def _check_domain_move(before, host, domain, redirect):
    deployed = _parameters(before or {})
    if deployed.get('RedirectOldHost') == 'true' and deployed.get('DeskHost') != host:
        raise ValueError('Set publication.redirect_old_host = false and provision both addresses before changing the host')
    # Rotating the certificate on an unchanged, already redirected desk moves no login.
    if redirect and ('RedirectOldHost' not in deployed or any(
            deployed.get(row['ParameterKey']) != row['ParameterValue'] for row in domain
            if row['ParameterKey'] != 'CertificateArn' or deployed.get('RedirectOldHost') != 'true')):
        raise ValueError('First provision both addresses with publication.redirect_old_host = false, then run desk verify')


def _check_domain(instance, host, certificate, zone_id, aliases):
    label = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
    if len(host) > 253 or not re.fullmatch(rf'{label}(?:\.{label})+', host):
        raise ValueError('publication.host must be a lowercase DNS name like house.example.org')
    arn = re.fullmatch(r'arn:aws:acm:([^:]+):[0-9]{12}:certificate/[0-9a-f-]{36}', certificate)
    if not arn or arn[1] != 'us-east-1':
        raise ValueError('publication.certificate_arn must be an ACM certificate ARN in us-east-1 (N. Virginia)')
    if not re.fullmatch(r'Z[A-Z0-9]{1,31}', zone_id):
        raise ValueError('publication.hosted_zone_id must be the Route 53 zone ID beginning with Z')
    result = _aws(instance, 'acm', 'describe-certificate', '--certificate-arn', certificate,
                  region='us-east-1', missing=True)
    cert = (result or {}).get('Certificate', {})
    if cert.get('Status') != 'ISSUED':
        raise ValueError('The selected ACM certificate must exist and be issued in us-east-1')
    names = {name.lower() for name in cert.get('SubjectAlternativeNames', [])}
    for address in (host, *aliases):
        if names.isdisjoint({address, '*.' + address.split('.', 1)[1]}):
            raise ValueError(f'The ACM certificate does not cover {address}')
    result = _aws(instance, 'route53', 'get-hosted-zone', '--id', zone_id, missing=True)
    zone = (result or {}).get('HostedZone', {})
    if not zone or zone.get('Config', {}).get('PrivateZone'):
        raise ValueError('publication.hosted_zone_id must identify an existing public Route 53 hosted zone')
    name = zone['Name'].rstrip('.').lower()
    for address in (host, *aliases):
        if address != name and not address.endswith('.' + name):
            raise ValueError(f'The public Route 53 hosted zone does not contain {address}')
    return name, result['DelegationSet']['NameServers']


def _check_delegation(name, name_servers):
    import dns.exception
    import dns.name
    import dns.resolver

    try:
        zone = dns.name.from_text(name)
        answer = dns.resolver.resolve(zone, 'NS', lifetime=6)
    except (dns.exception.DNSException, OSError):
        raise ValueError('Could not resolve the public Route 53 zone name servers') from None
    served = {row.target.canonicalize() for row in answer}
    expected = {dns.name.from_text(server).canonicalize() for server in name_servers}
    if answer.canonical_name != zone or not expected or served != expected:
        raise ValueError('Public DNS name servers do not match the selected Route 53 delegation set')


def _check_deployed_domain(instance, state, old, names):
    config = publication(instance)
    host, zone_id = config['host'], config['hosted_zone_id']
    zone, name_servers = _check_domain(instance, host, config['certificate_arn'], zone_id, names)
    distribution = _aws(instance, 'cloudfront', 'get-distribution', '--id', state['distribution'])['Distribution']
    name = urllib.parse.urlsplit(old).hostname
    settings = distribution['DistributionConfig']
    if (distribution['Status'] != 'Deployed' or distribution['DomainName'] != name
            or not settings['Enabled'] or {host, *names} != set(settings['Aliases'].get('Items', []))
            or settings['ViewerCertificate'].get('ACMCertificateArn') != config['certificate_arn']
            or settings['ViewerCertificate'].get('MinimumProtocolVersion') != 'TLSv1.2_2025'):
        raise ValueError('CloudFront has not deployed the selected host, certificate and TLS policy')
    for address in (host, *names):
        _check_dns(instance, zone_id, address, name)
    _check_delegation(zone, name_servers)


def _check_dns(instance, zone_id, host, name, *, allow_free=False):
    records = _aws(instance, 'route53', 'list-resource-record-sets', '--hosted-zone-id', zone_id,
                   '--start-record-name', host + '.', '--max-items', '100')
    rows = [r for r in records['ResourceRecordSets'] if r['Name'] == host + '.']
    if allow_free and not rows:
        return
    aliases = [r for r in rows if r['Type'] in {'A', 'AAAA', 'CNAME'}]
    if len(aliases) != 2 or {r['Type'] for r in aliases} != {'A', 'AAAA'}:
        raise ValueError(f'Check existing Route 53 records for {host} before assigning this name')
    for record in aliases:
        alias = record.get('AliasTarget', {})
        if alias.get('DNSName', '').rstrip('.') != name or alias.get('HostedZoneId') != 'Z2FDTNDATAQYW2':
            raise ValueError(f'Route 53 records for {host} must be aliases to this desk distribution')


@boundary('consume')
def budget(instance, *, check=False, apply=False, email=None):
    """One monthly bill per account. Never edit, replace or subscribe to an existing budget."""
    config = publication(instance)
    name = 'familiar-monthly-cost'
    plan = (f'{name} (profile {config.get("profile") or "default"}): account-wide monthly cost, '
            'email above $5, $15 and $30 USD. Alerts do not stop spending.')
    address = email or config.get('budget_email')
    if not (apply or check):
        return 'Dry run. ' + plan + (' Email configured.' if address else ' Set --email or publication.budget_email.')
    if not isinstance(address, str) or not re.fullmatch(r'[^\s@,]+@[^\s@,]+\.[^\s@,]+', address):
        raise ValueError('Set --email or publication.budget_email to one address')
    account = _aws(instance, 'sts', 'get-caller-identity')['Account']
    if not re.fullmatch(r'[0-9]{12}', account):
        raise ValueError('Unexpected AWS account identifier')
    target = ('--account-id', account, '--budget-name', name)
    current = _aws(instance, 'budgets', 'describe-budget', *target, '--show-filter-expression', missing=True)
    monthly = {'BudgetName': name, 'TimeUnit': 'MONTHLY', 'BudgetType': 'COST',
               'BudgetLimit': {'Amount': '30', 'Unit': 'USD'}}
    subscriber = {'SubscriptionType': 'EMAIL', 'Address': address}
    alerts = [{'NotificationType': 'ACTUAL', 'ComparisonOperator': 'GREATER_THAN',
               'ThresholdType': 'ABSOLUTE_VALUE', 'Threshold': n} for n in (5, 15, 30)]
    if current is None:
        if not apply:
            raise ValueError('Missing budget. ' + plan + ' Use --apply to create it.')
        _aws(instance, 'budgets', 'create-budget', '--account-id', account, '--budget', json.dumps(monthly),
             '--notifications-with-subscribers', json.dumps([
                 {'Notification': alert, 'Subscribers': [subscriber]} for alert in alerts]))
        return 'Created. ' + plan

    existing = current['Budget']
    limit = existing.get('BudgetLimit', {})
    if (existing.get('BudgetType') != 'COST' or existing.get('TimeUnit') != 'MONTHLY'
            or limit.get('Unit') != 'USD' or float(limit.get('Amount', 0)) != 30
            or any(existing.get(k) for k in ('CostFilters', 'FilterExpression', 'BillingViewArn',
                                             'AutoAdjustData', 'PlannedBudgetLimits'))):
        raise ValueError(f'Existing {name} has a different scope or limit. Left unchanged.')
    found = _aws(instance, 'budgets', 'describe-notifications-for-budget', *target)['Notifications']
    for alert in alerts:
        if not any(alert.items() <= row.items() for row in found) or subscriber not in _aws(
                instance, 'budgets', 'describe-subscribers-for-notification', *target,
                '--notification', json.dumps(alert))['Subscribers']:
            raise ValueError(f'Missing matching email alert above ${alert["Threshold"]} in {name}. Left unchanged.')
    return 'Verified. ' + plan


def _authorization(state):
    return 'Basic ' + base64.b64encode((state['login'] + ':' + state['password']).encode()).decode()


def shared_template():
    package = package_files('familiar.desk')
    template = package.joinpath('aws', 'stack.yaml').read_text(encoding='utf-8')
    choice_rules = package.joinpath('photo_choices.py').read_text(encoding='utf-8')
    redirect = package.joinpath('aws', 'domain-edge.js').read_text(encoding='utf-8')
    template = template.replace('        // DOMAIN_REDIRECT\n',
                                ''.join('        ' + line + '\n' for line in redirect.splitlines() if line))
    return template.replace('          # PHOTO_CHOICE_RULES\n',
                            ''.join('          ' + line + '\n' for line in choice_rules.splitlines()
                                    if line.strip() and not line.startswith('#')))


def request(url, *, authorization=None, data=None, method=None, follow_redirects=True):
    headers = {}
    if authorization:
        headers['Authorization'] = authorization
    if data is not None:
        headers.update({'Content-Type': 'application/json',
                        'X-Amz-Content-Sha256': hashlib.sha256(data).hexdigest()})
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None
        opener = urllib.request.build_opener() if follow_redirects else urllib.request.build_opener(NoRedirect)
        with opener.open(req, timeout=25) as response:
            return response.status, response.read(), {k.lower(): v for k, v in response.headers.items()}
    except urllib.error.HTTPError as error:
        return error.code, error.read(), {k.lower(): v for k, v in error.headers.items()}
    except urllib.error.URLError:
        raise RuntimeError('Desk HTTPS connection failed; retry after distribution deployment') from None


def _anonymous(state, *, extra=()):
    for path in ('/', '/graph.json', '/graph/tree.json', '/graph/cards.json', '/reader-manifest.json', '/api/feedback',
                 '/desk/asks.html', *extra):
        status, _, headers = request(state['url'] + path, follow_redirects=False)
        if state.get('login_mode') == 'personal':
            if status != 302 or headers.get('location') != '/auth/login':
                raise ValueError('Anonymous personal gate check failed; no family data may be uploaded')
            continue
        if status != 401 or 'Basic ' not in headers.get('www-authenticate', ''):
            raise ValueError('Anonymous gate check failed; no family data may be uploaded')


def _desk_addresses(state, outputs, *, redirect, names):
    _anonymous(state)
    addresses = [state['url']]
    old = outputs.get('CloudFrontUrl')
    if old and not redirect:
        _anonymous(state | {'url': old})
        addresses.append(old)
    elif old:
        code, _, headers = request(old + '/', follow_redirects=False)
        if code != 302 or headers.get('location') != state['url'] + '/':
            raise ValueError('Desk cloudfront.net address does not redirect to the selected host yet')
    for host, route in names.items():
        origin = 'https://' + host
        path = '/g/' + route['guest'] + '/' if 'guest' in route else ''
        _anonymous(state | {'url': origin}, extra=(path,) if path else ())
        if path:
            code, _, headers = request(state['url'] + path, follow_redirects=False)
            if code != 302 or headers.get('location') != origin + '/':
                raise ValueError('Guest address is not serving the old link yet')
        addresses.append(origin)
    return addresses


def _feedback_headroom(instance, before):
    reserved = 0
    if before:
        resource = _aws(instance, 'cloudformation', 'describe-stack-resource',
                        '--stack-name', before['StackId'], '--logical-resource-id', 'Feedback', missing=True)
        if resource:
            function = resource['StackResourceDetail'].get('PhysicalResourceId')
            if function:
                concurrency = _aws(instance, 'lambda', 'get-function-concurrency',
                                   '--function-name', function, missing=True)
                reserved = (concurrency or {}).get('ReservedConcurrentExecutions', 0)
    limits = _aws(instance, 'lambda', 'get-account-settings')['AccountLimit']
    unreserved = limits['UnreservedConcurrentExecutions']
    if unreserved - max(0, 5 - reserved) >= 100:
        return True
    account_cap = limits.get('ConcurrentExecutions')
    if type(account_cap) is int and account_cap <= 10 and reserved == 0:
        print(f'AWS account caps all Lambda executions at {account_cap}; omitting per-function reservation', flush=True)
        return False
    raise ValueError(f'Desk feedback needs 5 reserved Lambda executions. This region has {unreserved} '
                     f'unreserved and this desk already holds {reserved}; leave at least 100 unreserved.')


@boundary('consume')
@cloud_command
def provision(instance):
    from familiar.instance.writer import desk_secret, desk_transition
    from .accounts import mode
    login_mode = mode(instance)
    stack_name, family = _target(instance)
    host = publication(instance).get('host', '')
    domain = _domain_parameters(instance)
    names = doors.names(instance)
    redirect = _redirect_selected(instance)
    before = _stack(instance)
    _check_domain_move(before, host, domain, redirect)
    if domain:
        _check_domain(instance, *(parameter['ParameterValue'] for parameter in domain), aliases=names)
    previous = _outputs(before or {})
    if names and not (before and before['StackStatus'].endswith('_IN_PROGRESS')):
        distribution = urllib.parse.urlsplit(previous.get('CloudFrontUrl') or previous.get('Url', '')).hostname
        for alias in names:
            _check_dns(instance, publication(instance)['hosted_zone_id'], alias, distribution, allow_free=True)
    domain += [{'ParameterKey': 'RedirectOldHost', 'ParameterValue': str(redirect).lower()}]
    if before and not secret_path(instance).exists():
        raise ValueError('Existing stack has no local deployment state; restore .secrets/desk.txt '
                         'from its private backup; refusing to adopt it')
    if not secret_path(instance).exists():
        desk_secret(instance, {'schema_version': 1, 'login': random_secrets.token_urlsafe(9),
                              'password': random_secrets.token_urlsafe(27)})
    state = secrets(instance, deploying=True)
    if login_mode == 'personal' and not state.get('session_key'):
        state['session_key'] = random_secrets.token_urlsafe(48)
        desk_secret(instance, state)
    if before and not state.get('stack_id'):
        raise ValueError('Incomplete .secrets/desk.txt: missing stack_id for an existing stack; '
                         'restore its private state backup; refusing to adopt it')
    if before and state.get('stack_id') != before['StackId']:
        raise ValueError('Desk stack identity changed; refusing mutation')
    if before and not before['StackStatus'].endswith('_IN_PROGRESS'):
        doors.keep_open_guest_names(instance, before, previous, names)
    if redirect and _parameters(before).get('RedirectOldHost') != 'true':
        _verify(instance, redirect=False)
    reserve = True
    if not before or not before['StackStatus'].endswith('_IN_PROGRESS'):
        reserve = _feedback_headroom(instance, before)
    journal = instance._inside('.state/desk-transition.json')
    transition = json.loads(journal.read_bytes()) if journal.exists() else None
    resuming = transition is not None
    if transition:
        if not before or transition['stack_id'] != before['StackId']:
            raise ValueError('Desk transition stack identity changed; refusing mutation')
        if transition['to'] != login_mode:
            raise ValueError('Resume desk provision with publication.login=' + transition['to']
                             + ' before choosing another login mode')
        print('Resuming desk login transition; reconciling the owned stack and external gate', flush=True)
    elif before and state.get('login_mode', 'shared') != login_mode:
        transition = {'stack_id': before['StackId'], 'from': state.get('login_mode', 'shared'),
                      'to': login_mode, 'stage': 'withdrawing'}
        desk_transition(instance, transition)
    switched = (transition and transition['stage'] == 'updating'
                and bool(_outputs(before).get('UserPool')) == (login_mode == 'personal'))
    if before and login_mode == 'shared' and (state.get('login_mode') == 'personal'
                                              or _outputs(before).get('UserPool')) and not switched:
        if before['StackStatus'].endswith('_IN_PROGRESS'):
            raise ValueError('Wait for the personal stack deployment, then rerun desk provision')
        outputs = _outputs(before)
        if any(state.get(k) != outputs.get(v) for k, v in
               [('bucket', 'Bucket'), ('distribution', 'Distribution'), ('url', 'Url')]):
            raise ValueError('Restore the personal deployment state before switching to shared login')
        _anonymous(state)
        print('Withdrawing correspondence before opening shared login; '
              'a checked desk build and completed CDN invalidation are required', flush=True)
        try:
            _upload(instance, state, personal=False, force_invalidate=True)
        except (ValueError, RuntimeError) as error:
            raise RuntimeError('Shared login was not opened. Run desk build, then rerun desk provision; '
                               'wait for CDN invalidation to complete. ' + str(error)) from error
    if transition:
        transition['stage'] = 'updating'
        desk_transition(instance, transition)  # Persist intent before an accepted-but-lost response.
    auth_hash = hashlib.sha256(_authorization(state).encode()).hexdigest()
    operation = 'update-stack' if before else 'create-stack'
    if before and before['StackStatus'].endswith('_IN_PROGRESS'):
        print('Desk stack already deploying; checking it in this run', flush=True)
    else:
        if login_mode == 'personal':
            from .accounts import cloudfront_parameter, runtime_key, template, template_url
            from familiar.instance.writer import desk_private
            location = ({'TemplateURL': template_url(instance, before, names)} if before
                        else {'TemplateBody': template(bootstrap=True, config=publication(instance), names=names)})
            payload = {'StackName': stack_name, **location,
                'Capabilities': ['CAPABILITY_IAM'],
                'DeploymentConfig': {'Mode': 'EXPRESS', 'DisableRollback': True},
                'Parameters': [{'ParameterKey': 'SessionKey', 'ParameterValue': state['session_key']},
                               {'ParameterKey': 'AccessRuntimeKey', 'ParameterValue': runtime_key(before)},
                               {'ParameterKey': 'FamilyTag', 'ParameterValue': family},
                               {'ParameterKey': 'ReserveConcurrency', 'ParameterValue': 'true' if reserve else 'false'}]
                               + domain + cloudfront_parameter(before),
                'Tags': [{'Key': 'project', 'Value': 'familiar'}, {'Key': 'family', 'Value': family}]}
            path = desk_private(instance, 'desk-provision.json', payload)
            try:
                result = _aws(instance, 'cloudformation', operation, '--cli-input-json', 'file://' + str(path))
            finally:
                desk_private(instance, 'desk-provision.json', None)
        else:
            with TemporaryDirectory(prefix='familiar-template-') as temporary:
                path = Path(temporary) / 'shared.yaml'
                path.write_text(shared_template(), encoding='utf-8')
                result = _aws(instance, 'cloudformation', operation, '--stack-name', stack_name,
                    '--template-body', 'file://' + str(path), '--capabilities', 'CAPABILITY_IAM',
                    '--deployment-config', 'Mode=EXPRESS,DisableRollback=true',
                    '--parameters', json.dumps([{'ParameterKey': 'AuthHash', 'ParameterValue': auth_hash},
                                               {'ParameterKey': 'FamilyTag', 'ParameterValue': family},
                                               {'ParameterKey': 'ReserveConcurrency', 'ParameterValue': 'true' if reserve else 'false'}]
                                              + domain),
                    '--tags', 'Key=project,Value=familiar', 'Key=family,Value=' + family)
        if result.get('StackId'):
            state['stack_id'] = result['StackId']
            desk_secret(instance, state)
    # Bounded foreground wait, with progress. No process survives the command.
    deadline = time.monotonic() + 540
    while True:
        current = _stack(instance)
        if not current:
            raise ValueError('Desk stack is missing; rerun desk provision to create it')
        status = current['StackStatus']
        if status in {'CREATE_COMPLETE', 'UPDATE_COMPLETE'}:
            break
        if not status.endswith('_IN_PROGRESS'):
            raise RuntimeError('Desk stack did not complete: ' + status)
        if time.monotonic() >= deadline:
            raise RuntimeError('Desk stack still deploying; rerun desk provision')
        print('Desk stack: ' + status, flush=True)
        time.sleep(15)
    completed = _outputs(current)
    if (host and completed.get('Url') != 'https://' + host) or (not host and completed.get('CloudFrontUrl')):
        raise ValueError('The completed stack used a different desk host; rerun desk provision to apply the selected host')
    if (_parameters(current).get('RedirectOldHost') == 'true') != redirect:
        raise ValueError('The completed stack used a different redirect setting; rerun desk provision')
    if login_mode == 'personal':
        from .accounts import access_runtime
        doors.keep_open_guest_names(instance, current, completed, names)
        current = access_runtime(instance, current, state, names)
    outputs = _outputs(current)
    doors.check_deployed(names, outputs)
    missing = [k for k in ('Url', 'Bucket', 'Distribution', 'FeedbackUrl') if not outputs.get(k)]
    if missing:
        raise ValueError('Desk stack outputs are incomplete: ' + ', '.join(missing)
                         + '; correct the owned stack deployment, then rerun desk provision')
    state.update({'url': outputs['Url'], 'bucket': outputs['Bucket'],
                  'distribution': outputs['Distribution'], 'feedback_url': outputs['FeedbackUrl'],
                  'login_mode': login_mode})
    if login_mode == 'personal':
        from .accounts import configure
        for field, key in [('user_pool', 'UserPool'), ('user_client', 'UserClient'), ('session_store', 'SessionStore')]:
            if not outputs.get(key):
                raise ValueError('Personal stack output missing: ' + key)
            state[field] = outputs[key]
        desk_secret(instance, state)
        configure(instance, state, outputs, redirect=redirect, names=names)
    desk_secret(instance, state)
    # Express completion can precede CloudFront/DNS readiness. Wait in this
    # foreground operation; never upload a family while the gate is unproven.
    deadline = time.monotonic() + 240
    while True:
        try:
            addresses = _desk_addresses(state, outputs, redirect=redirect, names=names)
            if names or (host and login_mode == 'personal' and previous.get('DeskDoors')):
                from .accounts import verify_login
                _check_deployed_domain(instance, state, outputs['CloudFrontUrl'], names)
                verify_login(instance, state, outputs, addresses)
            break
        except (RuntimeError, ValueError):
            if time.monotonic() >= deadline:
                raise
            print('Waiting for the external desk gate', flush=True)
            time.sleep(15)
    state['anonymous_gate_verified'] = True
    desk_secret(instance, state)
    desk_transition(instance, None)
    return ('Desk login transition resumed and completed. ' if resuming else '') + (
            'Desk provisioned; anonymous requests redirect to personal sign-in; create identities with desk user add'
            if login_mode == 'personal' else
            'Desk provisioned; anonymous requests: 401; address and login saved in .secrets/desk.txt; '
            'correspondence is not published; enable personal logins to include it')


@boundary('consume')
@cloud_command
def publish(instance, *, rebuild=False):
    state = secrets(instance)
    from .accounts import mode
    if state.get('login_mode', 'shared') != mode(instance):
        raise ValueError('Desk login selection changed; run desk provision before publishing')
    current = _stack(instance)
    if not current or state.get('stack_id') != current['StackId']:
        raise ValueError('Provision this desk before publishing')
    outputs = _outputs(current)
    if any(state.get(k) != outputs.get(v) for k, v in
           [('bucket', 'Bucket'), ('distribution', 'Distribution'), ('url', 'Url')]):
        raise ValueError('Desk deployment state differs from the owned stack')
    _anonymous(state)
    if outputs.get('GuestDoor') and state.get('session_store') and outputs.get('SessionStore') == state['session_store']:
        from .guests import close_withdrawn
        close_withdrawn(instance, state)
    if rebuild:
        from .build import build
        print(f'Desk built: {build(instance)} delivery files')
    try:
        waiting = json.loads((instance.path('state') / 'desk-quarantine.json').read_text(encoding='utf-8'))['quarantine']
        print(f'Quarantine: {len(waiting)} contributions or versions wait for an uncommitted reference '
              '(not in this desk)', flush=True)
    except (OSError, ValueError, KeyError):
        print('Quarantine: unknown (desk built by an earlier engine)', flush=True)
    count = _upload(instance, state, personal=mode(instance) == 'personal')
    return ('Desk published: ' + str(count) + ' delivery files; credentials remain in .secrets/desk.txt'
            + ('; correspondence is not published; enable personal logins to include it'
               if mode(instance) == 'shared' else ''))


_SITE_MANIFEST = 'deploy/site-manifest.json.gz'


def _list_site(instance, state):
    result = _aws(instance, 's3api', 'list-objects-v2', '--bucket', state['bucket'], '--prefix', 'site/', timeout=120)
    if not isinstance(result, dict):
        return None
    if not any(k in result for k in ('Contents', 'Prefix', 'KeyCount', 'Name', 'RequestCharged')):
        return None
    remote = {}
    for row in result.get('Contents') or ():
        key = row.get('Key', '')
        if key.startswith('site/') and not key.startswith('site/g/'):
            remote[key.removeprefix('site/')] = (int(row.get('Size', -1)), str(row.get('ETag', '')).strip('"'))
    return remote


def _remote_site(instance, state, *, authoritative=False):
    """Return the inventory and whether a previous publish still needs invalidation."""
    pending = False
    if not authoritative:
        from familiar.instance.writer import desk_published
        head = _aws(instance, 's3api', 'head-object', '--bucket', state['bucket'], '--key', _SITE_MANIFEST, missing=True) or {}
        pending = head.get('Metadata', {}).get('publish') == 'pending'
        if not pending and head.get('ETag'):
            etag = str(head['ETag']).strip('"')
            cached = desk_published(instance)
            if (cached and cached.get('schema_version') == 1 and cached.get('bucket') == state['bucket']
                    and cached.get('etag') == etag and isinstance(cached.get('files'), dict)):
                return ('sha256', cached['files']), False
            with TemporaryDirectory(prefix='familiar-manifest-') as temporary:
                path = Path(temporary) / 'manifest.json.gz'
                got = _aws(instance, 's3api', 'get-object', '--bucket', state['bucket'],
                           '--key', _SITE_MANIFEST, str(path), missing=True)
                if got is not None and path.is_file():
                    try:
                        raw = path.read_bytes()
                        data = json.loads(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)
                        if (isinstance(data, dict) and data.get('schema_version') == 1
                                and data.get('bucket') == state['bucket'] and isinstance(data.get('files'), dict)):
                            desk_published(instance, {'schema_version': 1, 'bucket': state['bucket'],
                                                      'etag': str(got.get('ETag', etag)).strip('"'), 'files': data['files']})
                            return ('sha256', data['files']), False
                    except (OSError, ValueError):
                        pass
    listed = _list_site(instance, state)
    return (None if listed is None else ('etag', listed)), pending


def _save_manifest(instance, state, manifest):
    from familiar.instance.writer import desk_published
    payload = gzip.compress(json.dumps({'schema_version': 1, 'bucket': state['bucket'], 'files': manifest},
                                       ensure_ascii=False, separators=(',', ':')).encode('utf-8'))
    with TemporaryDirectory(prefix='familiar-manifest-') as temporary:
        path = Path(temporary) / 'manifest.json.gz'
        path.write_bytes(payload)
        metadata = ['--metadata', 'publish=pending'] if manifest is None else []
        put = _aws(instance, 's3api', 'put-object', '--bucket', state['bucket'], '--key', _SITE_MANIFEST,
                   '--body', str(path), '--content-type', 'application/json', '--content-encoding', 'gzip',
                   *metadata)
    etag = str(put.get('ETag', '')).strip('"') if isinstance(put, dict) else ''
    if etag and manifest is not None:
        desk_published(instance, {'schema_version': 1, 'bucket': state['bucket'], 'etag': etag, 'files': manifest})


def _delete_site(instance, state, keys):
    with TemporaryDirectory(prefix='familiar-s3-delete-') as temporary:
        payload = Path(temporary) / 'delete.json'
        for start in range(0, len(keys), 1000):
            batch = [{'Key': 'site/' + key} for key in keys[start:start + 1000]]
            payload.write_text(json.dumps({'Objects': batch, 'Quiet': True}, ensure_ascii=False), encoding='utf-8')
            result = _aws(instance, 's3api', 'delete-objects', '--bucket', state['bucket'],
                          '--delete', 'file://' + str(payload), timeout=120)
            if isinstance(result, dict) and result.get('Errors'):
                raise RuntimeError(f"S3 delete failed for {len(result['Errors'])} object(s)")


def _upload(instance, state, *, personal, force_invalidate=False):
    from familiar.instance.writer import desk_upload
    # A pending manifest has no trusted hashes. List S3 to see every object written before a crash.
    remote, pending = _remote_site(instance, state, authoritative=force_invalidate)
    mode = remote[0] if isinstance(remote, tuple) else None
    incremental = remote is not None
    with desk_upload(instance, personal=personal, remote=remote) as (directory, count, uploaded, stale, manifest):
        if personal:
            from familiar.instance.model import Instance
            from .accounts import mode as login_mode
            fresh = Instance(instance.root)
            current = _stack(fresh)
            latest = secrets(fresh)
            if (login_mode(fresh) != 'personal' or latest.get('login_mode') != 'personal'
                    or not current or current['StackId'] != state['stack_id']
                    or current['StackStatus'] not in {'CREATE_COMPLETE', 'UPDATE_COMPLETE'}
                    or not _outputs(current).get('UserPool')
                    or any(_outputs(current).get(v) != state.get(k) for k, v in
                           [('bucket', 'Bucket'), ('distribution', 'Distribution'), ('url', 'Url')])):
                raise ValueError('Personal upload is stale; run desk provision, then desk build and desk publish')
            if _outputs(current).get('PaperWithdrawalRequests') != '1':
                raise ValueError('Run desk provision before publishing: the cloud cannot receive paper removal requests yet')
            names = doors.names(fresh)
            doors.check_deployed(names, _outputs(current))
            for host in names:
                _anonymous(latest | {'url': 'https://' + host})
            _anonymous(latest)  # After staging, immediately before sending any owner bytes.
        invalidate = not incremental or bool(uploaded or stale) or pending or force_invalidate
        if invalidate and not pending:
            _save_manifest(instance, state, None)
        if not incremental:
            _aws(instance, 's3', 'sync', str(directory), 's3://' + state['bucket'] + '/site/',
                 '--exclude', 'g/*',
                 '--delete', '--cache-control', 'max-age=0,s-maxage=300,must-revalidate',
                 '--only-show-errors', binary=True, timeout=300)
        else:
            if uploaded:
                # The verified hash comparison already chose these files, including same-size replacements.
                _aws(instance, 's3', 'cp', str(directory), 's3://' + state['bucket'] + '/site/',
                     '--recursive', '--exclude', 'g/*',
                     '--cache-control', 'max-age=0,s-maxage=300,must-revalidate',
                     '--only-show-errors', binary=True, timeout=300)
            if stale:
                _delete_site(instance, state, stale)
            print(f'Desk sync ({mode}): {uploaded} uploaded, {len(stale)} deleted, {count - uploaded} unchanged', flush=True)
    if invalidate:
        invalidation = _aws(instance, 'cloudfront', 'create-invalidation',
                            '--distribution-id', state['distribution'], '--paths', '/*')
        print('Waiting for desk CDN invalidation to complete', flush=True)
        _aws(instance, 'cloudfront', 'wait', 'invalidation-completed',
             '--distribution-id', state['distribution'], '--id', invalidation['Invalidation']['Id'], timeout=600)
    else:
        print('Desk CDN: no changes, invalidation skipped', flush=True)
    if invalidate or mode != 'sha256':
        _save_manifest(instance, state, manifest)
    return count


@boundary('consume')
def verify(instance):
    return _verify(instance, redirect=_redirect_selected(instance))


def _verify(instance, *, redirect):
    state = secrets(instance)
    _domain_parameters(instance)
    config = publication(instance)
    current = _stack(instance)
    outputs = _outputs(current or {})
    host = config.get('host')
    if (not current or state['stack_id'] != current['StackId']
            or current['StackStatus'] not in {'CREATE_COMPLETE', 'UPDATE_COMPLETE'}
            or any(state.get(k) != outputs.get(v) for k, v in
                   [('bucket', 'Bucket'), ('distribution', 'Distribution'), ('url', 'Url'), ('feedback_url', 'FeedbackUrl')])
            or bool(outputs.get('CloudFrontUrl')) != bool(host)
            or (host and state['url'] != 'https://' + host)
            or (_parameters(current).get('RedirectOldHost') == 'true') != redirect):
        raise ValueError('Desk deployment does not match the selected host and redirect setting; run desk provision')
    names = doors.names(instance)
    doors.check_deployed(names, outputs)
    if host:
        _check_deployed_domain(instance, state, outputs['CloudFrontUrl'], names)
    addresses = _desk_addresses(state, outputs, redirect=redirect, names=names)
    if state.get('login_mode') == 'personal':
        from .accounts import verify_login
        verify_login(instance, state, outputs, addresses)
        result = ('Personal sign-in and sign-out redirects and Cognito URLs checked for ' + ', '.join(addresses)
                  + '. The owner verifies personal sign-in in a browser with an owner and a reader account')
    else:
        auth = _authorization(state)
        for address in addresses:
            for path in ('/', '/graph.json', '/reader-manifest.json', '/desk/asks.html', '/desk/progress.html'):
                status, _, _ = request(address + path, authorization=auth, follow_redirects=False)
                if status != 200:
                    raise ValueError(f'Shared sign-in delivery check failed at {address} ({status})')
        result = 'Shared sign-in and authenticated reader and desk verified at ' + ', '.join(addresses)
    if request(state['feedback_url'])[0] != 403:
        raise ValueError('Direct feedback origin must refuse anonymous requests')
    if request('https://' + state['bucket'] + '.s3.eu-north-1.amazonaws.com/site/graph.json')[0] != 403:
        raise ValueError('Direct S3 origin must refuse anonymous requests')
    return (result + '. Anonymous access blocked and direct S3/Lambda requests refused (403).'
            + (' DNS delegation, A/AAAA aliases and CloudFront deployment verified.' if host else '')
            + (' Old address redirects.' if redirect else ''))


def _fetch_attachment(instance, state, identity, item, version):
    from familiar.instance.writer import attachment_path, desk_feedback_file
    from .attachments import remote_attachment_key, stored_attachment
    stored_attachment(item)
    if type(version) is not int or version not in {1, 2}:
        raise ValueError('unknown attachment storage version')
    path = attachment_path(instance, identity, item['n'], item['kind'])
    present = path.is_file()
    if present:
        if path.stat().st_size != item['size']:
            raise ValueError('local original differs from its recorded size')
        raw = path.read_bytes()
    else:
        key = remote_attachment_key(identity, item, version)
        head = _aws(instance, 's3api', 'head-object', '--bucket', state['bucket'], '--key', key)
        if head['ContentLength'] != item['size']:
            raise ValueError('remote original differs from its recorded size')
        raw = _aws(instance, 's3', 'cp', f"s3://{state['bucket']}/{key}", '-',
                   '--only-show-errors', binary=True, timeout=300)
    if len(raw) != item['size'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
        raise ValueError('original differs from its SHA-256')
    if not present:
        desk_feedback_file(instance, identity, item['n'], item['kind'], raw)
    return not present


def _fetch_added(instance, state, envelope, key, item):
    from familiar.instance.writer import attachment_catalog, attachment_path, desk_add_feedback_file, desk_loopback
    from .attachments import display_name, stored_attachment
    identity = envelope['id']
    stored_attachment(item | {'n': 1})
    for row in attachment_catalog(instance, identity):
        if row['sha256'] == item['sha256']:
            path = attachment_path(instance, identity, row['n'], row['kind'], row['sha256'])
            if path.is_file():
                with path.open('rb') as stream:
                    if path.stat().st_size != item['size'] or hashlib.file_digest(stream, 'sha256').hexdigest() != item['sha256']:
                        raise ValueError('local original differs from its recorded size or SHA-256')
                return False
            break
    bucket = state['bucket']
    head = _aws(instance, 's3api', 'head-object', '--bucket', bucket, '--key', key)
    name = head.get('Metadata', {}).get('name64', '')
    item['name'] = display_name(base64.urlsafe_b64decode(name + '=' * (-len(name) % 4)).decode('utf-8'))
    if head['ContentLength'] != item['size']:
        raise ValueError('remote original differs from its recorded size')
    raw = _aws(instance, 's3', 'cp', f's3://{bucket}/{key}', '-', '--only-show-errors', binary=True, timeout=300)
    if len(raw) != item['size'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
        raise ValueError('original differs from its SHA-256')
    with desk_loopback(instance):
        return desk_add_feedback_file(instance, envelope, item, raw)


@boundary('consume')
@cloud_command
def fetch_feedback(instance):
    from familiar.instance.writer import desk_expire_feedback_writes, desk_feedback
    from familiar.instance.paper_withdrawals import KIND
    state = secrets(instance)
    current = _stack(instance)
    if not current or state.get('stack_id') != current['StackId'] or state.get('bucket') != _outputs(current).get('Bucket'):
        raise ValueError('Feedback target is not the owned desk stack')
    try:
        desk_expire_feedback_writes(instance, time.time())
    except OSError as error:
        print(f'Feedback scratch cleanup: {error}')
    rows = _aws(instance, 's3api', 'list-objects-v2', '--bucket', state['bucket'], '--prefix', 'feedback/inbox/')
    saved = received = failures = 0
    removals = []
    item_errors = (ValueError, TypeError, KeyError, OSError, RuntimeError)
    from .attachments import original_prefix, original_rows, remote_attachment_key, stored_attachment
    try:
        objects = _aws(instance, 's3api', 'list-objects-v2', '--bucket', state['bucket'],
                       '--prefix', 'feedback/attachments/').get('Contents', [])
        originals = {}
        for obj in objects:
            identity = obj['Key'].split('/')[2]
            originals.setdefault(identity, {})[obj['Key']] = obj
    except item_errors as error:
        print(f'Attachment listing: {error}')
        originals = None
        failures += 1
    for row in rows.get('Contents', []):
        key = row.get('Key', '') if isinstance(row, dict) else ''
        name = key.removeprefix('feedback/inbox/') if isinstance(key, str) else ''
        try:
            match = re.fullmatch(r'(?:guest/([a-f0-9-]{36})/([a-z0-9][a-z0-9-]{0,62})/)?([a-f0-9-]{36})\.json', name)
            if not match or row.get('Size', 0) > 24000:
                raise ValueError('unexpected feedback object name or size')
            identity = str(uuid.UUID(match[3]))
            destination = instance._inside('family/feedback/inbox/' + identity + '.json')
            existed = destination.is_file()
            content = _aws(instance, 's3', 'cp', 's3://' + state['bucket'] + '/' + key, '-',
                           '--only-show-errors', binary=True)
            data = json.loads(content)
            if (not isinstance(data, dict) or data.get('id') != identity or data.get('schema_version') != 1
                    or not isinstance(data.get('text', ''), str) or 'text' not in data and not data.get('files')):
                raise ValueError('malformed feedback')
            if match[1] and (data.get('guest_cut') != match[2] or data.get('sender', {}).get('sub') != match[1]
                             or not re.fullmatch('[a-z0-9][a-z0-9-]{0,95}', data.get('correspondent_id', ''))):
                raise ValueError('guest feedback binding differs from inbox')
        except item_errors as error:
            print(f'Feedback {name}: {error}')
            failures += 1
            continue
        try:
            reason = desk_feedback(instance, identity, content)
            if reason:
                print(f'Feedback {identity}: {reason}')
        except item_errors as error:
            print(f'Feedback {identity}: {error}')
            failures += 1
            try:
                recorded = destination.is_file() and destination.read_bytes() == content
            except OSError:
                recorded = False
            if not recorded:
                continue
        saved += not existed
        if data.get('kind') == KIND:
            removals.append(data)
            continue
        attachments = data.get('files', [])
        if not isinstance(attachments, list):
            print(f'Feedback {identity}: invalid attachment list')
            failures += 1
            continue
        seen = set()
        objects = (originals or {}).get(identity, {})
        version = data.get('attachment_storage', 1)
        for index, item in enumerate(attachments, 1):
            try:
                if not isinstance(item, dict) or item.get('n') in seen:
                    raise ValueError('invalid or repeated attachment row')
                stored_attachment(item)
                if version != 2 or originals is not None and remote_attachment_key(identity, item, 2) in objects:
                    received += _fetch_attachment(instance, state, identity, item, version)
                seen.add(item['n'])
            except item_errors as error:
                number = item.get('n') if isinstance(item, dict) and type(item.get('n')) is int else index
                print(f'Attachment {identity}/{number}: {error}')
                failures += 1
        sub = data.get('sender', {}).get('sub', '')
        if sub and objects:
            try:
                prefix = original_prefix(identity, sub)
                for item in original_rows(prefix, (obj for key, obj in objects.items() if key.startswith(prefix))):
                    try:
                        key = prefix + item['sha256'] + '.' + item['kind']
                        received += _fetch_added(instance, state, data, key, item)
                    except item_errors as error:
                        print(f'Attachment {identity}/{item["sha256"][:12]}: {error}')
                        failures += 1
            except item_errors as error:
                print(f'Attachments {identity}: {error}')
                failures += 1
    summary = (f'Feedback retrieved: {saved}' + (f', attached files: {received} (familiar intake attachment)' if received else '')
            + (f', failures: {failures} (see IDs above; retry after repair)' if failures else '')
            + '; original remote objects retained; no memory accepted')
    if removals:
        from familiar.instance.gate import fixed_inputs
        from .papers import inbox_row
        with fixed_inputs():
            return '\n'.join([*(inbox_row(instance, row) for row in removals), summary])
    return summary


@boundary('consume')
@cloud_command
def delete_stack(instance):
    """An explicit host operation, confined to this desk's tagged stack."""
    state = secrets(instance)
    current = _stack(instance)
    if not current or state.get('stack_id') != current['StackId']:
        raise ValueError('Refusing deletion: stack identity does not match this desk')
    _aws(instance, 'cloudformation', 'delete-stack', '--stack-name', current['StackId'])
    return 'Owned desk stack deletion requested; the bucket and feedback are retained; coordinates remain in .secrets/desk.txt'
