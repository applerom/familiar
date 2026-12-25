# START_MODULE_CONTRACT: MOD-DESK-ACCOUNTS
# PURPOSE: Manage host-created Cognito identities and revocable edge sessions for an owned desk.
# PRD_REF: docs/PRD.md#FAMILY-DESK
# INVARIANTS:
# - every identity mutation verifies the exact tagged stack and pool before use [review: engine lead]
# - host CLI identity operations share the family's cloud-command lock [review: engine lead]
# - the private request file is cleared after the AWS call and no password handout is kept [review: engine lead]
# - each issue sets a fresh readable permanent password; the user or host may still reset it [review: engine lead]
# - disabling, removal and reset revoke edge sessions before changing Cognito [review: engine lead]
# - the signing runtime is hash-pinned and its layer is owned by the same desk stack [review: engine lead]
# - the hosted function carries desk/attachments.py verbatim: one table of limits on loopback and hosted [review: engine lead]
# CHANGES_WITH:
# - MOD-DESK-AWS (personal template and outputs)
# - MOD-FAMILY-WRITER (transient AWS inputs)
# - MOD-DESK-ISSUE (same generator as the hosted form)
# :END_MODULE_CONTRACT
import json
import re
import secrets
import unicodedata
from urllib.parse import parse_qs, urlsplit
from importlib.resources import files

from familiar.instance.gate import boundary

from .issue import access_password
from .model import publication
from .aws import cloud_command
from . import doors

GUEST_DOOR_VERSION = '4'


def mode(instance):
    choice = publication(instance).get('login', 'shared')
    if choice not in {'shared', 'personal'}:
        raise ValueError('publication.login must be shared or personal')
    return choice


def compact(source, mark):
    """Full-line comments and blank lines stay in the repository, out of the 51,200-byte template body."""
    return '\n'.join(line for line in source.split('\n') if line.strip() and not line.lstrip().startswith(mark))


def template(*, bootstrap=False, config=None, names=None):
    from .attachments import STORAGE_BYTES
    root = files('familiar.desk').joinpath('aws')
    data = json.loads(root.joinpath('stack-accounts.json').read_text(encoding='utf-8'))
    cap = (config or {}).get('attachment_storage_bytes', STORAGE_BYTES)
    if type(cap) is not int or cap < 0:
        raise ValueError('publication.attachment_storage_bytes must be a nonnegative integer')
    variables = data['Resources']['Feedback']['Properties']['Environment']['Variables']
    variables['ATTACHMENT_STORAGE_BYTES'] = str(cap)
    data['Resources']['Login']['Properties']['FunctionCode'] = {'Fn::Sub': compact(
        root.joinpath('accounts-edge.js').read_text(encoding='utf-8') + '\n' +
        root.joinpath('domain-edge.js').read_text(encoding='utf-8'), '//')}
    doors.apply(data, names or {})
    code = data['Resources']['Feedback']['Properties']['Code']
    if bootstrap:
        return json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    data['Outputs']['PaperWithdrawalRequests'] = {'Value': '1'}
    data['Outputs']['GuestDoor'] = {'Value': GUEST_DOOR_VERSION}
    code['ZipFile'] = compact(root.joinpath('accounts-inbox.py').read_text(encoding='utf-8') + '\n' +
        files('familiar.desk').joinpath('feedback_offer.py').read_text(encoding='utf-8') + '\n' +
        files('familiar.desk').joinpath('photo_choices.py').read_text(encoding='utf-8') + '\n' +
        root.joinpath('accounts-auth.py').read_text(encoding='utf-8') + '\n' +
        files('familiar.desk').joinpath('issue.py').read_text(encoding='utf-8') + '\n' +
        root.joinpath('accounts-access.py').read_text(encoding='utf-8') + '\n' +
        # Attached scans and photographs: the loopback desk's own table of limits, then the S3 path.
        files('familiar.desk').joinpath('attachments.py').read_text(encoding='utf-8') + '\n' +
        root.joinpath('accounts-files.py').read_text(encoding='utf-8'), '#')
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'))


def template_url(instance, current, names):
    """Stage a content-addressed CloudFormation template in the checked stack's private bucket."""
    import hashlib
    from tempfile import TemporaryDirectory
    from pathlib import Path
    from .aws import _aws, _outputs
    bucket = _outputs(current).get('Bucket')
    if not bucket:
        raise ValueError('Owned desk stack has no bucket output; cannot stage the personal template')
    raw = template(config=publication(instance), names=names).encode('utf-8')
    key = 'runtime/templates/' + hashlib.sha256(raw).hexdigest() + '.json'
    with TemporaryDirectory(prefix='familiar-template-') as temporary:
        path = Path(temporary) / 'personal.json'
        path.write_bytes(raw)
        _aws(instance, 's3api', 'put-object', '--bucket', bucket, '--key', key, '--body', str(path),
             '--content-type', 'application/json')
    region = publication(instance).get('region', 'eu-north-1')
    return f'https://{bucket}.s3.{region}.amazonaws.com/{key}'


def cloudfront_parameter(stack):
    # The distribution depends on the client through the feedback origin.
    # Pass its existing name as input instead of introducing a template cycle.
    from .aws import _outputs
    if not stack:
        return []
    outputs = _outputs(stack)
    origin = outputs.get('CloudFrontUrl') or outputs.get('Url', '')
    match = re.fullmatch(r'https://([a-z0-9]+\.cloudfront\.net)', origin)
    if not match:
        raise ValueError('The owned stack has no CloudFront address for Cognito sign-in')
    return [{'ParameterKey': 'CloudFrontHost', 'ParameterValue': match[1]}]


# SigV4A signing requires AWS CRT, which is absent from the managed Python SDK.
# Pin the official CPython 3.13/arm64 wheel; the layer belongs to this same stack.
CRT_SHA256 = '3718daa98190bd829ea403c5633bf1f97bbd76be32d7065182dd177013192143'
CRT_URL = ('https://files.pythonhosted.org/packages/64/24/'
    '91fe77fd1a39d3a7da78dad45ac34cb3472b733ccf7ef8893c356df8bae2/'
    'awscrt-0.38.1-cp313-abi3-manylinux2014_aarch64.manylinux_2_17_aarch64.whl')
CRT_KEY = 'runtime/awscrt-0.38.1-arm64-' + CRT_SHA256 + '.zip'


def runtime_key(stack):
    return next((p.get('ParameterValue', '') for p in (stack or {}).get('Parameters', [])
        if p['ParameterKey'] == 'AccessRuntimeKey'), '')


def access_runtime(instance, current, state, names):
    """Bootstrap the owned bucket, then attach its stack-managed signing layer."""
    if runtime_key(current) == CRT_KEY:
        return current
    import hashlib
    import io
    import tempfile
    import time
    import urllib.request
    from pathlib import Path
    from zipfile import ZipFile
    from familiar.instance.writer import desk_private
    from .aws import _aws, _outputs, _parameters, _stack
    print('Preparing the pinned AWS signing runtime for this desk', flush=True)
    with urllib.request.urlopen(CRT_URL, timeout=30) as response:
        wheel = response.read(12 * 1024 * 1024)
    if hashlib.sha256(wheel).hexdigest() != CRT_SHA256:
        raise ValueError('AWS signing runtime digest differs; no deployment performed')
    with tempfile.TemporaryDirectory(prefix='familiar-signing-') as temporary:
        path = Path(temporary) / 'runtime.zip'
        with ZipFile(io.BytesIO(wheel)) as archive, ZipFile(path, 'w') as layer:
            for item in archive.infolist():
                if item.filename.startswith('/') or '..' in item.filename.split('/'):
                    raise ValueError('Invalid signing runtime archive')
                layer.writestr('python/' + item.filename, archive.read(item))
        _aws(instance, 's3api', 'put-object', '--bucket', _outputs(current)['Bucket'],
            '--key', CRT_KEY, '--body', str(path))
    parameters = _parameters(current)
    payload = {'StackName': current['StackId'], 'TemplateURL': template_url(instance, current, names),
        'Capabilities': ['CAPABILITY_IAM'],
        'Parameters': [{'ParameterKey': 'SessionKey', 'ParameterValue': state['session_key']},
            {'ParameterKey': 'FamilyTag', 'ParameterValue': publication(instance)['family_tag']},
            {'ParameterKey': 'AccessRuntimeKey', 'ParameterValue': CRT_KEY},
            {'ParameterKey': 'ReserveConcurrency', 'UsePreviousValue': True}]
            + [{'ParameterKey': key, 'ParameterValue': parameters[key]}
               for key in ('DeskHost', 'CertificateArn', 'HostedZoneId', 'RedirectOldHost') if key in parameters]
            + cloudfront_parameter(current)}
    request = desk_private(instance, 'desk-runtime.json', payload)
    try:
        _aws(instance, 'cloudformation', 'update-stack', '--cli-input-json', 'file://' + str(request))
    finally:
        desk_private(instance, 'desk-runtime.json', None)
    deadline = time.monotonic() + 540
    while True:
        stack = _stack(instance)
        if stack and stack['StackId'] == current['StackId'] and stack['StackStatus'] == 'UPDATE_COMPLETE':
            return stack
        if not stack or not stack['StackStatus'].endswith('_IN_PROGRESS') or time.monotonic() > deadline:
            raise RuntimeError('Signing runtime deployment incomplete; rerun desk provision')
        print('Desk signing runtime: ' + stack['StackStatus'], flush=True)
        time.sleep(15)


def target(instance, *, guest=False, names=None):
    from .aws import _stack, _outputs
    from .model import secrets as read_secrets
    if mode(instance) != 'personal':
        raise ValueError('Personal users require publication.login = "personal"; provision that desk first')
    state = read_secrets(instance)
    current = _stack(instance)
    outputs = _outputs(current) if current else {}
    if (not current or current['StackId'] != state.get('stack_id') or
            not outputs.get('UserPool') or outputs.get('UserPool') != state.get('user_pool') or
            outputs.get('SessionStore') != state.get('session_store')):
        raise ValueError('Personal identity target differs from the owned desk stack; run desk provision')
    guest_versions = {GUEST_DOOR_VERSION} if names is not None else {'2', '3', GUEST_DOOR_VERSION}
    if guest and (state.get('login_mode') != 'personal' or outputs.get('GuestDoor') not in guest_versions
                  or current['StackStatus'] not in {'CREATE_COMPLETE', 'UPDATE_COMPLETE'}
                  or any(state.get(k) != outputs.get(v) for k, v in
                         [('bucket', 'Bucket'), ('distribution', 'Distribution'), ('url', 'Url')])):
        raise ValueError('Guest doors require an updated personal stack. Run desk provision first.')
    if names is not None:
        doors.check_deployed(names, outputs)
    return state


def put_edge(instance, state, key, value):
    from .aws import _aws
    # Conditional callers read the record after acquiring the store version,
    # including on conflict, so a change to this key cannot pass revalidation.
    for attempt in range(3):
        etag = _aws(instance, 'cloudfront-keyvaluestore', 'describe-key-value-store',
                    '--kvs-arn', state['session_store'])['ETag']
        replacement = value() if callable(value) else value
        if replacement is None:
            return
        try:
            _aws(instance, 'cloudfront-keyvaluestore', 'put-key', '--kvs-arn', state['session_store'],
                 '--if-match', etag, '--key', key, '--value', json.dumps(replacement, separators=(',', ':'))
                 if isinstance(replacement, dict) else replacement)
            return
        except RuntimeError as exc:
            if attempt == 2 or 'ConflictException' not in str(exc):
                raise


def _client(instance, outputs):
    from .aws import _aws
    return _aws(instance, 'cognito-idp', 'describe-user-pool-client',
                '--user-pool-id', outputs['UserPool'], '--client-id', outputs['UserClient'])['UserPoolClient']


def _oauth_urls(addresses):
    return {'CallbackURLs': [origin + '/auth/callback' for origin in addresses],
            'LogoutURLs': [origin + '/auth/login' for origin in addresses]}


def configure(instance, state, outputs, *, redirect, names):
    from .aws import _aws
    app = _client(instance, outputs)
    addresses = [outputs['Url']]
    if outputs.get('CloudFrontUrl') and not redirect:
        addresses.append(outputs['CloudFrontUrl'])
    addresses.extend('https://' + host for host in names)
    urls = _oauth_urls(addresses)
    if any(app.get(key) != value for key, value in urls.items()):
        # A fresh stack first learns its CloudFront name after creating the distribution.
        _aws(instance, 'cognito-idp', 'update-user-pool-client', '--cli-input-json', json.dumps({
            'UserPoolId': state['user_pool'], 'ClientId': state['user_client'],
            'SupportedIdentityProviders': ['COGNITO'], 'AllowedOAuthFlowsUserPoolClient': True,
            'AllowedOAuthFlows': ['code'], 'AllowedOAuthScopes': ['openid', 'aws.cognito.signin.user.admin'],
            **urls,
            'ReadAttributes': ['sub', 'email', 'custom:role', 'custom:person', 'custom:session'],
            'WriteAttributes': ['email'], 'PreventUserExistenceErrors': 'ENABLED',
            'EnableTokenRevocation': True, 'AccessTokenValidity': 1, 'IdTokenValidity': 1,
            'RefreshTokenValidity': 1, 'TokenValidityUnits': {'AccessToken': 'hours', 'IdToken': 'hours',
                'RefreshToken': 'days'}, 'ExplicitAuthFlows': ['ALLOW_REFRESH_TOKEN_AUTH']}))
    put_edge(instance, state, 'session-key', state['session_key'])


def verify_login(instance, state, outputs, addresses):
    from .aws import request
    if (not outputs.get('UserPool') or outputs.get('UserPool') != state.get('user_pool')
            or not outputs.get('UserClient') or outputs.get('UserClient') != state.get('user_client')):
        raise ValueError('The owned stack and local Cognito deployment state differ; run desk provision')
    app = _client(instance, outputs)
    if (not app.get('AllowedOAuthFlowsUserPoolClient') or 'code' not in app.get('AllowedOAuthFlows', [])
            or any(set(app.get(key, [])) != set(value) for key, value in _oauth_urls(addresses).items())):
        raise ValueError('Cognito callback or logout configuration does not match the desk addresses')
    for origin in addresses:
        if request(origin + '/auth/login', follow_redirects=False)[0] != 200:
            raise ValueError(f'Personal sign-in page unavailable at {origin}')
        for path, target, parameter, return_path in (
                ('start', '/oauth2/authorize', 'redirect_uri', '/auth/callback'),
                ('logout', '/logout', 'logout_uri', '/auth/login')):
            status, _, headers = request(origin + '/auth/' + path, follow_redirects=False)
            url = urlsplit(headers.get('location', ''))
            query = parse_qs(url.query)
            if (status != 302 or url.scheme != 'https' or url.path != target
                    or not re.fullmatch(r'[a-z0-9-]+\.auth\.[a-z0-9-]+\.amazoncognito\.com', url.hostname or '')
                    or query.get('client_id') != [outputs['UserClient']]
                    or query.get(parameter) != [origin + return_path]):
                raise ValueError(f'Personal sign-in or sign-out redirect failed at {origin}')


def attributes(user):
    return {a['Name']: a['Value'] for a in user.get('UserAttributes', user.get('Attributes', []))}


def username_for(person, identity):
    name = (person.get('names') or [{}])[0]
    name = name.get('given') or name.get('display') or identity
    cyrillic = dict(zip('абвгдеёжзийклмнопрстуфхцчшщъыьэюя',
        ['a','b','v','g','d','e','e','zh','z','i','i','k','l','m','n','o','p','r','s','t','u','f','kh','ts','ch','sh','shch','','y','','e','yu','ya'], strict=True))
    latin = ''.join(cyrillic.get(c, c) for c in name.lower()).replace('ł', 'l')
    latin = unicodedata.normalize('NFKD', latin).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', latin).strip('-')[:30] or 'relative'


def _private_call(instance, operation, payload):
    # AWS CLI errors and process command lines must never contain the password.
    from familiar.instance.writer import desk_private
    from .aws import _aws
    path = desk_private(instance, 'cognito-request.json', payload)
    try:
        return _aws(instance, 'cognito-idp', operation, '--cli-input-json', 'file://' + str(path))
    finally:
        desk_private(instance, 'cognito-request.json', None)


@boundary('consume')
@cloud_command
def execute(instance, args, *, owner_page=False):
    from familiar.instance.writer import desk_private
    from .aws import _aws
    guest = getattr(args, 'guest', None)
    correspondent = getattr(args, 'correspondent', None)
    if (guest is not None) != (correspondent is not None) or guest is not None and (
            owner_page or args.user_action != 'add' or args.person or args.role != 'reader'):
        raise ValueError('Use --guest SLUG and --correspondent ID together, without a family role or person')
    state = target(instance, guest=guest is not None, names=doors.names(instance) if guest is not None else None)
    pool = state['user_pool']
    action = args.user_action
    if owner_page and action not in {'list', 'add', 'reset', 'disable'}:
        raise ValueError('Unsupported account action')
    if action == 'list':
        users = _aws(instance, 'cognito-idp', 'list-users', '--user-pool-id', pool).get('Users', [])
        rows = []
        for user in users:
            attr = attributes(user)
            person = attr.get('custom:person', '')
            subject = {'person': person}
            if attr.get('custom:role') == 'guest':
                slug, contact, _ = person.split(':')
                subject = {'guest_cut': slug, 'correspondent_id': contact, 'person': ''}
            rows.append({'username': user['Username'], 'role': attr.get('custom:role', ''),
                **subject, 'enabled': user['Enabled'],
                'status': user['UserStatus'], 'last_login': None})
        listing = {'users': rows, 'last_login_note': 'Cognito does not return last sign-in in ListUsers'}
        return listing if owner_page else json.dumps(listing, ensure_ascii=False, indent=2)
    if action in {'add', 'reset', 'disable'}:
        username = args.username
        if (action != 'add' or username is not None) and not valid_username(username):
            raise ValueError('Username must contain 1–64 Latin letters, digits, dots, hyphens or underscores')
    if action == 'add':
        users = _aws(instance, 'cognito-idp', 'list-users', '--user-pool-id', pool).get('Users', [])
        if guest is not None:
            from .guests import binding
            person = binding(instance, state, guest, correspondent)
            role = 'guest'
            username = args.username or 'guest-' + secrets.token_hex(5)
        else:
            from .build import read_build
            paths = read_build(instance)
            graph = json.loads(paths['graph.json'].read_bytes())
            role, person = args.role, args.person
            if role not in ('reader', 'owner') or person not in graph['people']:
                raise ValueError('Person is absent from the checked desk graph; build the desk and use its person ID')
            username = args.username or username_for(graph['people'][person], person)
            aliases = graph.get('identityAliases', {})
            assigned = [attributes(user).get('custom:person') for user in users]
            if owner_page and (role != 'reader' or not living_name(graph['people'][person])
                               or any(aliases.get(pid, pid) == person for pid in assigned)):
                raise ValueError('Select a living relative without a login')
        existing = {u['Username'].lower() for u in users}
        if username.lower() in existing:
            if args.username:
                raise ValueError('Username already exists; choose another --username or use desk user reset')
            username += '-' + secrets.token_hex(3)
        password, session = access_password(), secrets.token_hex(16)
        attrs = {'custom:role': role, 'custom:person': person, 'custom:session': session}
        if args.email:
            attrs.update({'email': args.email, 'email_verified': 'true'})
        result = _private_call(instance, 'admin-create-user', {'UserPoolId': pool, 'Username': username,
            'TemporaryPassword': password, 'MessageAction': 'SUPPRESS',
            'UserAttributes': [{'Name': k, 'Value': v} for k, v in attrs.items()]})
        _private_call(instance, 'admin-set-user-password', {'UserPoolId': pool, 'Username': username,
                                                            'Password': password, 'Permanent': True})
        sub = attributes(result['User'])['sub']
        put_edge(instance, state, 'user:' + sub, {'enabled': True, 'session': session})
        return handout(username, password, owner_page)
    username = args.username
    user = _aws(instance, 'cognito-idp', 'admin-get-user', '--user-pool-id', pool, '--username', username)
    attr = attributes(user)
    if owner_page and (attr.get('custom:role') != 'reader' or not user['Enabled']):
        raise ValueError('Select an enabled relative account')
    session = secrets.token_hex(16)
    # Revocation happens before Cognito mutation. A partial failure stays closed.
    put_edge(instance, state, 'user:' + attr['sub'], {'enabled': False, 'session': session})
    if action == 'remove':
        _aws(instance, 'cognito-idp', 'admin-delete-user', '--user-pool-id', pool, '--username', username)
        desk_private(instance, 'desk-user-' + username + '.json', None)
        return 'User removed; previous sessions revoked'
    _aws(instance, 'cognito-idp', 'admin-update-user-attributes', '--user-pool-id', pool, '--username', username,
         '--user-attributes', json.dumps([{'Name': 'custom:session', 'Value': session}]))
    if action == 'reset':
        password = access_password()
        _private_call(instance, 'admin-set-user-password', {'UserPoolId': pool, 'Username': username,
                                                        'Password': password, 'Permanent': True})
        put_edge(instance, state, 'user:' + attr['sub'], {'enabled': user['Enabled'], 'session': session})
        return handout(username, password, owner_page)
    _aws(instance, 'cognito-idp', 'admin-' + action + '-user', '--user-pool-id', pool, '--username', username)
    if action == 'enable':
        put_edge(instance, state, 'user:' + attr['sub'], {'enabled': True, 'session': session})
    return {} if owner_page else 'User ' + ('enabled' if action == 'enable' else 'disabled') + '; previous sessions revoked'


def valid_username(username):
    return isinstance(username, str) and bool(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', username))


def living_name(person):
    from familiar.tree.identities import marked_for_deletion
    display = person.get('namePresentation', {}).get('display') or person.get('name') or ''
    if (person.get('living') is True and display.strip() and not marked_for_deletion(person)
            and display.strip().casefold() not in {
                'имя не записано', 'name not recorded', 'imienia nie zapisano', 'namnet är inte antecknat'}):
        return display
    return None


def handout(username, password, owner_page):
    if owner_page:
        return {'username': username, 'password': password}
    return (f'Username: {username}\nPassword (shown once): {password}\n'
            'Works immediately. Deliver privately. If lost, issue a new password with desk user reset.')
