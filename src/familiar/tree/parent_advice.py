"""Find a one-parent branch that can be mistaken for a second marriage."""

from collections import defaultdict

from .life import recorded


REJECTED = {'rejected', 'disproved', 'declined', 'conflict'}


def single_parent_findings(graph):
    people, parents, unions = graph['people'], defaultdict(dict), defaultdict(list)
    for edge in graph['edges']:
        child, parent = edge.get('child'), edge.get('parent')
        if child in people and parent in people and edge.get('status') not in REJECTED:
            parents[child][parent] = edge
    for family in graph['families']:
        if family.get('status') in REJECTED:
            continue
        father, mother = family.get('husband'), family.get('wife')
        if father in people and mother in people and father != mother:
            unions[father].append((mother, family))
            unions[mother].append((father, family))
            for child in family.get('children', []):
                parents[child].setdefault(father, {})
                parents[child].setdefault(mother, {})

    for child, links in parents.items():
        if len(links) != 1 or child not in people:
            continue
        (parent, edge), = links.items()
        possible = unions[parent]
        reason = edge.get('other_parent_reason')
        if len(possible) != 1 or isinstance(reason, str) and reason.strip():
            continue
        other, family = possible[0]
        if child == other or not recorded(family):
            continue
        yield {'check': 'single-parent-known-union', 'location': child,
               'message': f'{child} has only one parent link ({parent}); its one known union is with {other}. '
                          f'If the evidence supports it, link {other} with the appropriate weight. '
                          'Otherwise record other_parent_reason on the existing parent link.'}
