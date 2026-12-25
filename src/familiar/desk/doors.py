"""One private TOML table of DNS names. Only this house's rows go to its stack."""
import hashlib
import json
import re
import tomllib

from .model import publication


def names(instance):
    config = publication(instance)
    if 'door_table' not in config:
        return {}
    if config.get('login') != 'personal' or not config.get('host'):
        raise ValueError('publication.door_table requires a personal desk with a custom host')
    path = instance.root / config['door_table']
    table = tomllib.loads(path.read_text(encoding='utf-8-sig'))
    label = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
    houses, guests, selected = {}, set(), {}
    for host, row in table.items():
        if len(host) > 253 or not re.fullmatch(rf'{label}(?:\.{label})+', host):
            raise ValueError(f'Use a lowercase DNS name in the door table: {host}')
        if (not isinstance(row, dict) or set(row) not in ({'house'}, {'house', 'feed'}, {'house', 'guest'})
                or not isinstance(row.get('house'), str) or not re.fullmatch('[a-z0-9-]{1,40}', row['house'])):
            raise ValueError(f'Give {host} a house tag and at most one feed or guest')
        tag = row['house']
        if len(row) == 1:
            if tag in houses:
                raise ValueError(f'Two primary hosts for house {tag}')
            houses[tag] = host
            continue
        kind = 'guest' if 'guest' in row else 'feed'
        slug = row[kind]
        if not isinstance(slug, str) or not re.fullmatch('[a-z0-9][a-z0-9-]{0,62}', slug):
            raise ValueError(f'Invalid {kind} slug for {host}')
        if kind == 'guest':
            if (tag, slug) in guests:
                raise ValueError(f'Two names for guest cut {slug} of {tag}')
            guests.add((tag, slug))
        if tag == config['family_tag']:
            selected[host] = {kind: slug}
    if houses.get(config['family_tag']) != config['host']:
        raise ValueError('Door table primary name must match publication.host and family_tag')
    for host, row in table.items():
        primary = houses.get(row['house'])
        if not primary or primary.split('.', 1)[1] != host.split('.', 1)[1]:
            raise ValueError(f'{host} needs a primary house name under the same domain')
    return dict(sorted(selected.items()))


def encoded(doors):
    return json.dumps(doors, separators=(',', ':'), sort_keys=True)


def digest(doors):
    return hashlib.sha256(encoded(doors).encode()).hexdigest() if doors else ''


def check_deployed(doors, outputs):
    if outputs.get('DeskDoors', '') != digest(doors):
        raise ValueError('Desk names differ from the deployed stack. Run desk provision first.')


def keep_open_guest_names(instance, stack, outputs, selected):
    """An open cut keeps its deployed address until its generation is revoked."""
    deployed = outputs.get('DeskDoors')
    if not deployed or deployed == digest(selected):
        return
    from . import aws, guests
    response = aws._aws(instance, 'cloudformation', 'get-template', '--stack-name', stack['StackId'],
                        '--template-stage', 'Original')
    body = response['TemplateBody']
    template = json.loads(body) if isinstance(body, str) else body
    variables = template['Resources']['Feedback']['Properties']['Environment']['Variables']
    previous = json.loads(variables.get('DESK_DOORS', '{}'))
    if digest(previous) != deployed:
        raise ValueError('Cannot confirm the deployed names. Restore the previous door table and finish desk provision first.')
    for host, row in previous.items():
        if 'guest' not in row or selected.get(host) == row:
            continue
        slug = row['guest']
        if guests._record(instance, {'session_store': outputs['SessionStore']}, slug).get('enabled'):
            raise ValueError(f'Cannot remove or reassign {host} while guest cut {slug} is open. Run desk guest remove {slug} first.')


def apply(data, doors):
    """Generate the DNS, certificate aliases, login URLs and both gates together."""
    resources = data['Resources']
    edge = resources['Login']['Properties']['FunctionCode']
    edge['Fn::Sub'] = edge['Fn::Sub'].replace('${DeskDoors}', encoded(doors))
    if not doors:
        return
    if len(edge['Fn::Sub'].replace('${DeskHost}', 'x' * 253).encode()) > 10240:
        raise ValueError('Too many names for the 10 KB CloudFront function')
    data['Outputs']['DeskDoors'] = {'Value': digest(doors)}
    resources['Feedback']['Properties']['Environment']['Variables']['DESK_DOORS'] = encoded(doors)
    distribution = resources['Distribution']['Properties']['DistributionConfig']
    distribution['Aliases']['Fn::If'][1].extend(doors)
    records = resources['DeskDns']['Properties']['RecordSets']
    primary = records.copy()
    client = resources['UserClient']['Properties']
    for host in doors:
        records.extend(record | {'Name': host} for record in primary)
        client['CallbackURLs'].append('https://' + host + '/auth/callback')
        client['LogoutURLs'].append('https://' + host + '/auth/login')
