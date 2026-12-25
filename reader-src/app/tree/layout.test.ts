import {expect, test} from 'bun:test';
import {buildModel,isPerson,lifeLabel,type Row} from './model';
import {fitView,layoutTree,levelRange} from './layout';
import {buildOverview,mapTarget} from './overview';
import {myLines,myStories} from './my-lines';
import {findPeople} from '../search';
import {clanSteps,clanTurn,treeDirections} from './thread';
import {degree,sharedLines} from '../guest-kin';

test('one saved given name follows the selected marriage and search finds any saved surname', () => {
  const people = {
    p: {id: 'p', name: 'Carolina Ferrolho', sex: 'f', names: [{given: '', display: 'Carolina Ferrolho', type: 'recorded'}],
      namePresentation: {
        byLanguage: {ru: 'Каролина Феррольо', pl: 'Karolina Ferrolho'},
        givenByLanguage: {ru: 'Каролина', pl: 'Karolina'},
        birthNameByLanguage: {ru: 'Каролина Брамбл', pl: 'Karolina Bramble'},
        birthSurnameByLanguage: {ru: 'Брамбл', pl: 'Bramble'},
        marriedBySpouse: {a: {ru: 'Феррольо', pl: 'Ferrolho'}, b: {ru: 'Силва', pl: 'Silva'}}
      }},
    a: {id: 'a', name: 'Amaro Ferrolho'},
    b: {id: 'b', name: 'Amaro Silva'},
    c: {id: 'c', name: 'Amaro Costa'},
  };
  const data = {root:'a',people,families:['a','b','c'].map(husband=>({husband,wife:'p'})),edges:[],sources:{}};
  const model = buildModel(data, {languageCode:'ru'});
  const tile = layoutTree(model, 'p', 390, 1, 660, 'b').tiles.find(t=>t.id==='p');
  expect(tile?.spouse).toBe('b');
  expect(model.familyName('p', tile?.spouse)).toMatchObject({
    name:'Каролина Силва', maiden:'Брамбл', other:['Феррольо']
  });
  expect(model.familyName('p', 'c')).toMatchObject({name:'Каролина Брамбл', maiden:''});
  expect(model.familyName('p', 'co-parent')).toMatchObject({name:'Каролина Феррольо', maiden:'Брамбл'});
  expect(model.info.p.short).toBe('Каролина Феррольо');
  expect(findPeople(people, model, 'Bramble')).toEqual([{id:'p', byName:true}]);
  expect(findPeople(people, model, 'Каролина Силва')).toEqual([{id:'p', byName:true}]);
  expect(buildModel(data, {languageCode:'pl'}).info.p.short).toBe('Karolina Ferrolho');
  expect(people.p.names[0].display).toBe('Carolina Ferrolho');
});

test('an empty birth presentation keeps a sourced reading ahead of a kin estimate', () => {
  const person = {id: 'p-amaro', name: 'Amaro Ferrolho', cardPresentation: {birth: ''}, birthGuess: {year: 1885},
    events: [{type: 'birth', date: '1896', status: 'candidate', provenance: ['age-paper']}]};
  const sources = {'age-paper': {id: 'age-paper', kind: 'archive-record', title: 'Invented service paper'}};
  const make = (row: Row, cited = sources) => buildModel({people: {'p-amaro': row}, sources: cited, families: [], edges: []}).info['p-amaro'];
  expect(make(person)).toMatchObject({birth: 1896, birthText: '≈1896', approx: true, guess: undefined});
  expect(make({...person, cardPresentation: {birth: '', birthKind: 'withheld'}}).birthText).toBe('');
  expect(make(person, {'age-paper': {id: 'age-paper', kind: 'archive-record', title: ''}})).toMatchObject({
    birthText:'',guess:{year:1885}
  });
  const withFact=(label:string,text:string)=>make({...person,events:[],facts:[{label,text,status:'verified',sources:['age-paper']}]});
  expect(withFact('Birth','16/28.05.1896, followed by baptism.').birthText).toBe('1896');
  expect(withFact('Birth','Amaro’s daughter was born in 1918.').birthText).toBe('');
  expect(lifeLabel(withFact('Baptism','28 May 1896, Brookfield.'),{placeRoles:{baptism:'bapt.:'}},'en')).toBe('bapt. 1896');
  expect(lifeLabel(make({...person,living:false}),{born:'born'},'en')).toBe('≈1896');
  expect(lifeLabel(make({...person,living:true}),{born:'born'},'en')).toBe('≈1896');
});

// On a phone, the old fit clipped the child's tile while the panel listed the child.
test('the tree counts known relatives and fits the central couple with its children', () => {
  const people: Record<string, Row> = {};
  const edges: Row[] = [];
  function add(id: string, birth?: number) {
    people[id] = {id, name: 'Person ' + id, events: birth ? [{tag: 'BIRT', date: String(birth)}] : []};
  }
  function parent(child: string, parent: string, role: string, status = 'export') {
    edges.push({child,parent,role,status});
  }
  add('home',2000);
  add('mate',2001);
  add('child',2024);
  add('mate-child',2025);
  parent('child','home','отец');
  parent('child','mate','мать');
  parent('mate-child','mate','мать');
  for (let i=1; i<=8; i++) {
    add('ancestor'+i,2000-i*28);
    parent(i===1?'home':'ancestor'+(i-1),'ancestor'+i,'отец');
  }
  add('mother',1974);
  parent('home','mother','мать');
  for (const [id,birth] of [['oldest',1996],['earlier-in-tree',undefined],['later-in-tree',undefined]] as const) {
    add(id,birth);
    parent(id,'ancestor1','отец','hypothesis');
    parent(id,'mother','мать');
  }
  for (let i=0; i<286; i++) {
    add('cousin'+i,2020);
    parent('cousin'+i,'oldest','мать');
  }
  add('unrelated');
  const model = buildModel({root:'home',people,edges,families:[{husband:'home',wife:'mate'}]});
  const inferred = buildModel({root:'home',people,edges:edges.filter(e=>e.child!=='home'),families:[]});
  expect(inferred.connectionLevel(inferred.spouseConnection('home','mate'))).toBe(1);
  expect(inferred.connectionLevel(inferred.spouseConnection('ancestor1','mother'))).toBe(3);
  for (const width of [390,1440]) {
    for (const center of ['home','mate']) {
      const tree = layoutTree(model,center,width,5);
      expect(tree.peopleCount).toBe(302);
      expect(tree.tiles.map(tile => tile.id).sort()).toEqual([
        'ancestor1','ancestor2','ancestor3','ancestor4','ancestor5','child','home','mate','mate-child','mother',
      ]);
      expect(tree.links.filter(link => link.kind === 'parent')).toHaveLength(6);
      expect(tree.links.filter(link => link.kind === 'union')).toHaveLength(2);
      expect(tree.tiles.every(tile => tile.w > tile.h && tile.h > 0)).toBe(true);
      expect(tree.tiles.find(tile => tile.id === 'home')?.stackLayers).toBe(3);
      expect(tree.tiles.find(tile => tile.id === 'mate')?.stackLayers).toBe(0);
      const children = tree.tiles.filter(tile => tile.gen < 0);
      expect(children.map(tile => tile.id)).toEqual(['child','mate-child']);
      expect(children.every(tile => tile.y > tree.rootBottom && tile.y === children[0].y)).toBe(true);
      expect(tree.familyBottom).toBe(Math.max(...children.map(tile => tile.y + tile.h)));
    }
  }
});

test('parent versions below 0.3 stay on the card and the next pair draws dotted', () => {
  const people = Object.fromEntries(['child','father','mother','other-father','other-mother','weak-father','weak-mother']
    .map(id=>[id,{id,name:'Person '+id}]));
  const edges = [['father','mother',.8],['other-father','other-mother',.6],['weak-father','weak-mother',.29]]
    .flatMap(([father,mother,weight])=>[father,mother].map((parent,i)=>({child:'child',parent,weight,role:i?'мать':'отец'})));
  edges[3].weight=.3;
  const m=buildModel({root:'child',people,edges});
  expect(m.parents('child').slots.map(s=>s?.id)).toEqual(['father','mother']);
  expect(m.parents('child').versions.map(s=>s.id)).toEqual(['weak-father','weak-mother']);
  expect(m.children('weak-father')).toEqual([]);
  expect(m.children('other-mother')).toEqual(['child']);
  expect(layoutTree(m,'other-father',390,1).links.find(l=>l.kind==='child')?.status).toBe('probable');
});

test('a shared drop keeps its dotted parent tie when either parent is centred', () => {
  const people=Object.fromEntries(['father','mother','child','sibling'].map(id=>[id,{id,name:'Person '+id}]));
  const edges=['child','sibling'].flatMap(child=>['father','mother'].map((parent,i)=>({
    child,parent,role:i?'мать':'отец',weight:child==='child'&&i?.4:1,basis:'Invented birth entry'
  })));
  const m=buildModel({root:'father',people,edges});
  for(const parent of ['father','mother']){
    const links=layoutTree(m,parent,390,1).links.filter(l=>l.kind==='child');
    expect(links.find(l=>l.ids.includes('child'))?.status).toBe('probable');
    expect(links.find(l=>l.ids.includes('sibling'))?.status).toBe('export');
  }
  expect(m.relation('mother','child')?.sure).toBe(false);
  expect(m.relation('father','child')?.sure).toBe(true);
});

test('a nameless parent joins the branches through its centre without a card', () => {
  const people={child:{name:'Child'},sibling:{name:'Sibling'},joint:{name:'Name not recorded'}};
  const edges=['child','sibling'].map(child=>({child,parent:'joint',role:'мать',status:'export'}));
  const m=buildModel({root:'child',people,edges});
  const tree=layoutTree(m,'child',390,1);
  const joint=tree.tiles.find(tile=>tile.id==='joint')!;
  expect(isPerson(m.info.joint)).toBe(false);
  expect(tree.links.find(link=>link.ids.includes('joint'))?.d.endsWith(`${joint.x+joint.w/2},${joint.y+joint.h/2}`)).toBe(true);
});

// A probable branch (0.3–0.5) is drawn above the family's person; missing generations keep their rows; below 0.3 only
// the leading origin of a person with nobody above, as a weak branch, from 0.1; the anchor shows the way down.
test('a possible ancestor stands above missing generations and a weak one is not drawn', () => {
  const people: Record<string, Row> = {};
  for (const [id, birth, sex] of [['home', 1990], ['father', 1960], ['grandfather', 1930], ['elder', 1800], ['elder-father', 1770], ['stranger', 1740], ['faint', 1870], ['found-mother', 1900, 'F'], ['elder-son', 1830]] as [string, number, string?][])
    people[id] = {id, sex: sex || 'M', name: 'Person ' + id, events: [{tag: 'BIRT', date: String(birth)}]};
  const edges: Row[] = [['home', 'father'], ['father', 'grandfather'], ['elder', 'elder-father'], ['elder-son', 'elder']].map(([child, parent]) => ({child, parent, role: 'отец', status: 'export'}));
  // what the engine leaves of a probable identity: the found mother on a junction with the version's weight
  edges.push({child: 'grandfather', parent: 'found-mother', role: 'мать', status: 'hypothesis', weight: .45, identity: 'found-son'});
  const associations = [{type: 'possible_ancestor', from: 'elder', to: 'grandfather', weight: .35, missing: 2, missing_max: 3}, {type: 'possible_parent', from: 'stranger', to: 'elder-father', weight: .2}, {type: 'possible_parent', from: 'faint', to: 'found-mother', weight: .05}];
  const model = buildModel({root: 'home', people, edges, associations});
  expect(model.ancestorsOf('home').get('elder')?.n).toBe(6);
  for (const width of [390, 1440]) {
    const tree = layoutTree(model, 'home', width, 8);
    const gen = (id: string) => tree.tiles.find(tile => tile.id === id)?.gen;
    const haze = tree.tiles.filter(tile => tile.gap);
    // 1930 → 1800: four generations up, so three missing, within the recorded two to three
    expect(haze.map(tile => tile.gen).sort()).toEqual([3, 4, 5]);
    expect([gen('elder'), gen('elder-father'), gen('found-mother'), gen('stranger'), gen('faint')]).toEqual([6, 7, 3, 8, undefined]);
    expect(tree.tiles.find(tile => tile.id === 'stranger')?.status).toBe('weak');
    expect(tree.tiles.filter(tile => ['elder', 'elder-father', 'found-mother'].includes(tile.id)).every(tile => tile.status === 'probable')).toBe(true);
    expect(tree.visible.has(haze[0].id)).toBe(false);
  }
  // The way down through missing generations ran behind the first child's card and read as "his son". It keeps clear of
  // every named child's card, with one child or many: the missing one is a place of its own in their row.
  const along = (d: string) => {
    const [x0, y, ...r] = d.match(/-?[\d.]+/g)!.map(Number);
    const y0 = r.length === 7 ? r.shift()! : y; // a straight stem out of the ring, then the curve
    const [ax, ay, bx, by, x3, y3] = r.length === 1 ? [x0, y0, x0, r[0], x0, r[0]] : r;
    return Array.from({length: 41}, (_, i) => { const t = i / 40, u = 1 - t;
      return [u ** 3 * x0 + 3 * u * u * t * ax + 3 * u * t * t * bx + t ** 3 * x3, u ** 3 * y0 + 3 * u * u * t * ay + 3 * u * t * t * by + t ** 3 * y3]; });
  };
  for (const n of [1, 4, 9]) {
    for (let i = Object.keys(people).filter(id => id.startsWith('son')).length + 1; i < n; i++) { people['son' + i] = {id: 'son' + i, sex: 'M', name: 'Person son' + i, events: [{tag: 'BIRT', date: String(1830 + i * 2)}]}; edges.push({child: 'son' + i, parent: 'elder', role: 'отец', status: 'export'}); }
    const model = buildModel({root: 'home', people, edges, associations});
    for (const width of [390, 1440]) {
      const down = layoutTree(model, 'elder', width, 2);
      expect([down.tiles.filter(tile => tile.gap).length, down.visible.has('grandfather')]).toEqual([3, true]);
      const kids = down.tiles.filter(tile => tile.gen < 0 && !tile.gap && tile.id !== 'grandfather');
      expect([kids.length, down.tiles.find(tile => tile.place)?.y]).toEqual([n, kids[0].y]);
      for (const link of down.links.filter(link => link.ids.includes('grandfather'))) for (const [at, y] of along(link.d)) {
        const x = at + down.linkOffset;
        expect(kids.filter(k => x > k.x - 4 && x < k.x + k.w + 4 && y > k.y - 4 && y < k.y + k.h + 4).map(k => k.id)).toEqual([]);
      }
    }
  }
});

test('a centuries-long gap stays dotted and both of its ends can be reached', () => {
  const people: Record<string, Row> = {};
  const edges: Row[] = [];
  for (let n = 0; n <= 8; n++) {
    people['near'+n] = {name: 'Reader '+n, events: [{tag: 'BIRT', date: String(2000 - n*32)}]};
    if (n) edges.push({child: 'near'+(n-1), parent: 'near'+n, role: 'отец', status: 'export'});
  }
  people.older = {name:'Older Reader', events:[{type:'floruit', date:'1430'}]};
  const associations = [{type:'possible_ancestor', from:'older', to:'near8', missing:9, weight:.55, main_line:true}];
  const model = buildModel({root:'near0', people, edges, associations});
  for (const width of [390,1440]) {
    const range = levelRange(model, 'near0', width, 640);
    expect(range.turns.slice(-2)).toEqual([8,18]);
    const up = layoutTree(model, 'near0', width, range.max);
    const down = layoutTree(model, 'older', width, 1);
    expect(up.depth).toBe(18);
    expect(up.visible.has('older') && down.visible.has('near8')).toBe(true);
    for (const view of [up,down]) {
      const gap = view.tiles.filter(t=>t.gap);
      expect(gap).toHaveLength(9);
      expect(gap.every(tile=>tile.status==='probable')).toBe(true);
      expect(gap.flatMap(tile=>tile.yearMark?[tile.yearMark]:[])).toEqual([1500,1600,1700]);
    }
    const fit = fitView(up,width,640,true);
    expect(fit.y + up.tiles.find(t=>t.id==='older')!.y*fit.k).toBeLessThan(80);
  }
  expect(buildOverview(model)?.years.get('older')).toBe(1430);
});

test('a range starting at zero can stay short while a baptism keeps its own date', () => {
  const people = {reader:{name:'Reader',events:[{type:'baptism',date:'1794',status:'verified'}],
    birthGuess:{year:1790,exact:1792}}, elder:{name:'Elder Reader'}};
  const associations = [{type:'possible_ancestor',from:'elder',to:'reader',missing:0,missing_max:1,weight:.55,main_line:true}];
  const model = buildModel({root:'reader',people,edges:[],associations});
  const tree = layoutTree(model,'reader',390);
  expect(tree.tiles.some(tile=>tile.gap)).toBe(false);
  expect(tree.links.find(link=>link.ids.includes('elder'))?.status).toBe('probable');
  expect(lifeLabel(model.info.reader,{placeRoles:{baptism:'bapt.:'}},'en')).toBe('bapt. 1794');
});

// The family's main line is drawn as a probable line whatever its weight; assumptions above it keep the chain whole.
test('a main line below 0.3 is drawn as the main branch and a chain of assumptions does not break', () => {
  const people: Record<string, Row> = {};
  for (const [id, birth, sex] of [['home', 1990], ['great', 1910], ['p1', 1885], ['p1-mother', 1860, 'F'], ['p2', 1850], ['p3', 1820], ['p3-father', 1790], ['p1-son', 1915]] as [string, number, string?][])
    people[id] = {id, sex: sex || 'M', name: 'Person ' + id, events: [{tag: 'BIRT', date: String(birth)}]};
  const edges: Row[] = [{child: 'home', parent: 'great', role: 'отец', status: 'export'}, {child: 'p1', parent: 'p1-mother', role: 'мать', status: 'export'}, {child: 'p3', parent: 'p3-father', role: 'отец', status: 'export'}, {child: 'p1-son', parent: 'p1', role: 'отец', status: 'export'}];
  const associations = [{type: 'possible_parent', from: 'p1', to: 'great', weight: .1, main_line: true}, {type: 'possible_parent', from: 'p2', to: 'p1', weight: .2}, {type: 'possible_parent', from: 'p3', to: 'p2', weight: .15}];
  const tree = layoutTree(buildModel({root: 'home', people, edges, associations}), 'home', 1440, 6);
  const tile = (id: string) => tree.tiles.find(t => t.id === id);
  expect(['p1', 'p2', 'p3', 'p3-father', 'p1-mother'].map(id => tile(id)?.status)).toEqual(['probable', 'probable', 'probable', 'export', 'export']);
  expect(['p1', 'p2', 'p3', 'p3-father'].map(id => !!tile(id)?.assumed)).toEqual([true, true, true, false]);
  // A possible son with no missing generation stood below his documented brother, read as his son.
  const kids = layoutTree(buildModel({root: 'home', people, edges, associations}), 'p1', 1440, 3).tiles.filter(t => t.gen < 0);
  expect(kids.map(t => [t.id, t.y === kids[0].y, t.status])).toEqual([['great', true, 'probable'], ['p1-son', true, 'export']]);
});

// A revision list's spelling (old letters, the act's case) reached the tiles; the reader's language decides.
test('a tile carries the name in the reader language, else the family name, never the document spelling', () => {
  const names = [{given: 'Fedora', surname: 'Invented', type: 'recorded'}, {given: 'Fedor', surname: 'Invented', type: 'inferred'}];
  const people = {p: {id: 'p', name: 'Fedor Invented', names, namePresentation: {display: 'Fedor Invented', byLanguage: {pl: 'Teodor Invented'}}}};
  const [pl, sv] = ['pl', 'sv'].map(languageCode => buildModel({root: 'p', people, edges: []}, {languageCode}).info.p);
  expect([pl.short, pl.givenName, sv.short, sv.givenName]).toEqual(['Teodor Invented', 'Teodor', 'Fedor Invented', 'Fedor']);
});

// The first brother's wife stood between the brothers, crossing her parents' lines with theirs.
test('two siblings see their own households and keep the original chapter addresses', () => {
  const people = Object.fromEntries([... 'abcdefgh'].map(id => [id, {id,name:id}]));
  const edges = ['ac','bc','de','fg','ha','hd'].map(([child,parent])=>({child,parent,status:'verified'}));
  const data = {root:'a',people,edges,families:[{husband:'b',wife:'f'}]};
  const all=buildModel(data),lines=(id:string)=>myLines(all,id,data,{})!.familyPeople;
  expect([...lines('a')].sort().join('')).toBe('abcdeh');
  expect([...lines('b')].sort().join('')).toBe('abcfg');
  const book={chapters:[{person:'f'},{person:'d'}]} as any;
  expect(myStories([book,{chapters:[{person:'f'}]} as any],lines('a'))).toEqual([book]);
  expect([...all.familyPeople].sort().join('')).toBe('abcdefgh');
});

// One vanishing point for both sides made a wife's long line lean over the husband's short one, as if kin.
test('the husband and the wife grow two crowns with open sky between them, crossed only by a shared ancestor', () => {
  const people: Record<string, Row> = {};
  const edges: Row[] = [];
  const add = (id: string, birth: number, sex = 'M') => { people[id] = {id, sex, name: 'Person ' + id, events: [{tag: 'BIRT', date: String(birth)}]}; };
  const parent = (child: string, id: string, role: string) => edges.push({child, parent: id, role, status: 'export'});
  add('he', 1985); add('she', 1987, 'F'); add('kid', 2015);
  parent('kid', 'he', 'отец'); parent('kid', 'she', 'мать');
  const husband = ['he'], wife = ['she'];
  for (const [id, child, role] of [['he-f', 'he', 'отец'], ['he-m', 'he', 'мать'], ['he-ff', 'he-f', 'отец'], ['he-mf', 'he-m', 'отец'], ['he-mm', 'he-m', 'мать']]) {
    add(id, 1960 - (id.length - 4) * 28, role === 'мать' ? 'F' : 'M'); parent(child, id, role); husband.push(id);
  }
  // The wife's side is traced eight generations up, two people in every row.
  for (let g = 1, child = 'she'; g <= 8; g++) {
    const f = 'she-f' + g, mo = 'she-m' + g;
    add(f, 1987 - g * 28); add(mo, 1987 - g * 28, 'F');
    parent(child, f, 'отец'); parent(child, mo, 'мать');
    wife.push(f, mo);
    child = f;
  }
  // Husband and wife are distant cousins: one ancestor of both, drawn once.
  add('common', 1880);
  parent('he-ff', 'common', 'отец'); parent('she-m3', 'common', 'отец');
  const model = buildModel({root: 'he', people, edges, families: [{husband: 'he', wife: 'she'}]});
  for (const width of [390, 1440]) for (const center of ['he', 'she']) {
    const tree = layoutTree(model, center, width, 9);
    const drawn = (ids: string[], from = 1) => tree.tiles.filter(tile => ids.includes(tile.id) && tile.gen >= from);
    expect(drawn(wife).length).toBe(16);
    // In every row the husband's side stands wholly left of the wife's, a line's gap between them at least.
    for (let gen = 1; gen <= 9; gen++) {
      const row = (ids: string[]) => drawn(ids).filter(tile => tile.gen === gen);
      if (row(husband).length && row(wife).length)
        expect(Math.min(...row(wife).map(tile => tile.x)) - Math.max(...row(husband).map(tile => tile.x + tile.w + tile.stackLayers * 4))).toBeGreaterThan(8);
    }
    // The sky: a vertical band between the crowns, rising from between the couple, that no tile of either side enters.
    // On a phone the near rows share the whole width to keep names readable; the sky opens in the historical rows.
    const from = width < 560 ? 3 : 1;
    const skyFrom = Math.max(...drawn(husband, from).map(tile => tile.x + tile.w + tile.stackLayers * 4));
    const skyTo = Math.min(...drawn(wife, from).map(tile => tile.x));
    const [he, she] = ['he', 'she'].map(id => tree.tiles.find(tile => tile.id === id)!);
    expect(skyTo - skyFrom).toBeGreaterThan(8);
    expect(Math.min(skyTo, she.x) - Math.max(skyFrom, he.x + he.w)).toBeGreaterThan(8);
    const common = tree.tiles.filter(tile => tile.id === 'common');
    expect(common).toHaveLength(1);
    expect(common[0].x < skyTo && common[0].x + common[0].w > skyFrom).toBe(true);
    // One generation, one size on both sides of the sky.
    for (const gen of [1, 2, 3]) expect(new Set(drawn([...husband, ...wife]).filter(tile => tile.gen === gen).map(tile => tile.w)).size).toBe(1);
  }
  // The map of the whole family on the time scale keeps the same halves: the seam holds the child and the shared one.
  const ov = buildOverview(model)!;
  const xs = (ids: string[]) => ids.map(id => ov.pos.get(id)!.x);
  for(const x of xs(['kid','common'])){
    expect(x).toBeGreaterThan(Math.max(...xs(husband)));
    expect(x).toBeLessThan(Math.min(...xs(wife)));
  }
  // A crowded line keeps to its own band: a cousin's large family never lies over the mother's line beside it.
  const nest = ['he-ff', 'he-f', 'u'];
  add('u', 1934); parent('u', 'he-ff', 'отец');
  for (let i = 0; i < 6; i++) for (let j = 0; j < 3; j++) {
    const c = 'u' + i, g = c + '-' + j;
    if (!j) { add(c, 1955 + i * 3); parent(c, 'u', 'отец'); nest.push(c); }
    add(g, 1975 + i * 3 + j); parent(g, c, 'отец'); nest.push(g);
  }
  const family=buildModel({root:'he',people,edges,families:[{husband:'he',wife:'she'}]});
  const crowded=buildOverview(family)!;
  for(const [id,{x,y}] of crowded.pos){
    const hit=mapTarget(crowded,family,x,y,.1,true)!;
    expect([hit.id,mapTarget(crowded,family,x,y,hit.zoom,true)]).toEqual([id,{id,zoom:0}]);
  }
  const at = (ids: string[]) => ids.map(id => crowded.pos.get(id)!.x);
  expect(Math.max(...at(nest))).toBeLessThan(Math.min(...at(['he-m', 'he-mf', 'he-mm'])));
  expect(Math.max(...at([...nest, 'he-m', 'he-mf', 'he-mm']))).toBeLessThan(crowded.pos.get('kid')!.x);
});

// A phone drew a couple with seven children so small that their parents turned to initials.
test('a wide row of children pans sideways and never shrinks the parents to initials', () => {
  const people: Record<string, Row> = {};
  const edges: Row[] = [];
  const add = (id: string, birth: number, sex = 'M') => { people[id] = {id, sex, name: 'Person ' + id, events: [{tag: 'BIRT', date: String(birth)}]}; };
  add('he', 1815); add('she', 1820, 'F');
  for (const [id, child, role] of [['hf', 'he', 'отец'], ['hm', 'he', 'мать'], ['sf', 'she', 'отец'], ['sm', 'she', 'мать']]) {
    add(id, 1790, role === 'мать' ? 'F' : 'M'); edges.push({child, parent: id, role, status: 'export'});
  }
  const kids = (n: number) => {
    for (let i = 0; i < 9; i++) delete people['k' + i];
    edges.splice(4);
    for (let i = 0; i < n; i++) { add('k' + i, 1840 + i * 2); edges.push({child: 'k' + i, parent: 'he', role: 'отец', status: 'export'}, {child: 'k' + i, parent: 'she', role: 'мать', status: 'export'}); }
    return buildModel({root: 'he', people, edges, families: [{husband: 'he', wife: 'she'}]});
  };
  const fit = (n: number) => { const tree = layoutTree(kids(n), 'he', 390, 2, 700); return {tree, ...fitView(tree, 390, 700)}; };
  const wide = fit(8);
  expect(wide.tree.box.x1 - wide.tree.box.x0).toBeGreaterThan(390);
  const parents = wide.tree.tiles.filter(tile => tile.gen === 1);
  expect(parents).toHaveLength(4);
  for (const tile of parents) expect(tile.scale * wide.k).toBeGreaterThanOrEqual(.7);
  // One or two children, or a wide screen with room for all: the whole drawn family is in the picture, as before.
  const few = fit(2);
  expect(few.tree.frame).toEqual(few.tree.box);
  const tree = layoutTree(kids(6), 'he', 1040, 2, 760), all = fitView(tree, 1040, 760);
  expect(all.k).toBeCloseTo(Math.min(1.45, (760 - 12) / (tree.box.y1 - tree.box.y0), (1040 - 12) / (tree.box.x1 - tree.box.x0)));
});

// A line copied link by link from one book (0.7 each) was drawn as firm as a line of records all the way up.
test('the whole tree fades a line by every link on the way down; records stay firm', () => {
  const people: Record<string, Row> = {}, edges: Row[] = [];
  const add = (id: string, birth: number) => { people[id] = {id, sex: 'M', name: 'Person ' + id, events: [{tag: 'BIRT', date: String(birth)}]}; };
  add('home', 1990);
  for (let i = 1; i <= 12; i++) {
    add('b' + i, 1990 - i * 30); add('r' + i, 1990 - i * 30);
    edges.push({child: i === 1 ? 'home' : 'b' + (i - 1), parent: 'b' + i, role: 'отец', status: 'export', weight: .7});
  }
  for (let i = 1; i <= 12; i++) edges.push({child: i === 1 ? 'b0' : 'r' + (i - 1), parent: 'r' + i, role: i === 1 ? 'мать' : 'отец', status: 'verified'});
  add('b0', 1992); edges.push({child: 'b0', parent: 'home', role: 'отец', status: 'verified'});
  const model = buildModel({root: 'b0', people, edges, guestAncestor: 'b0'});
  const ov = buildOverview(model)!;
  const lines = sharedLines(model, 'home')!;
  expect([lines.top, lines.guest.n, lines.family.n]).toEqual(['home', 1, 0]);
  expect(degree(7, 6, 'm', 'ru')).toBe('шестиюродный дядя');
  expect(degree(6, 7, 'f', 'ru')).toBe('шестиюродная племянница');
  // 0.98 · 0.7 = 0.69 firm; · 0.7 = 0.48 probable; four links down 0.24: our version
  expect(['b1', 'b2', 'b4', 'b12'].map(id => ov.hold.get(id))).toEqual([1, 2, 3, 3]);
  expect(ov.hold.get('r12')).toBe(1);
});

// One possible_ancestor link from a reconstituted parish drew the whole nest (178 people) as the family's tree.
test('a possible origin is drawn and counted as a line with its brothers and sisters, not the nest it touches', () => {
  const people: Record<string, Row> = {}, edges: Row[] = [];
  const add = (id: string, birth: number, sex = 'M') => { people[id] = {id, sex, name: 'Person ' + id, events: [{tag: 'BIRT', date: String(birth)}]}; };
  const parent = (child: string, p: string, role = 'отец') => edges.push({child, parent: p, role, status: 'verified'});
  add('home', 1990); add('father', 1960); parent('home', 'father');
  // the nest: the anchor, his father, his brother, the brother's son, the anchor's own son, a stranger's yard
  for (const [id, y] of [['anchor', 1864], ['anchor-father', 1830], ['brother', 1866], ['nephew', 1890], ['son', 1890], ['yard', 1860], ['rival', 1894]] as const) add(id, y);
  parent('anchor', 'anchor-father'); parent('brother', 'anchor-father'); parent('nephew', 'brother'); parent('son', 'anchor');
  const associations = [
    {type: 'possible_ancestor', from: 'anchor', to: 'father', weight: .13, main_line: true, missing: 1, status: 'hypothesis'},
    {type: 'possible_parent', from: 'rival', to: 'father', weight: .02, status: 'hypothesis'},
    {type: 'sibling', from: 'yard', to: 'nephew', status: 'hypothesis'}];
  const m = buildModel({root: 'home', people, edges, associations});
  expect([...m.familyPeople].sort()).toEqual(['anchor', 'anchor-father', 'brother', 'father', 'home']);
  expect([...buildOverview(m)!.pos.keys()].sort()).toEqual([...m.familyPeople].sort());
  // the nest is reached from its anchor: his own son stands on his card and on the stage
  expect(m.children('anchor')).toEqual(['son']);
});

test('guest turns follow each clan through private slots and stop at a different head from the guest anchor', () => {
  const people = Object.fromEntries(['north','parent','mate','guest','south','son','loose'].map(id=>[id,{id,name:id}]));
  const model=buildModel({
    root:'guest',guestAncestor:'guest',people:{...people,slot:{}},
    clans:{north:['north'],parent:['north'],mate:['north'],guest:['north'],south:['south'],son:['south'],loose:['north']},
    edges:[['slot','north'],['parent','slot'],['guest','parent'],['son','south']].map(([child,parent])=>({child,parent,role:'отец',status:'verified'})),
    families:[{husband:'mate',wife:'parent'},{husband:'son',wife:'parent'}],
    unjoined:['loose'],householdCount:1
  });
  const path=treeDirections(model);
  const step=(id:string)=>clanSteps(model,path,id);
  expect(model.homes).toEqual(['guest']);
  expect(step('guest').up?.id).toBe('parent');
  expect(step('mate').up?.id).toBe('slot');
  expect(step('parent').up?.id).toBe('slot');
  expect(step('slot').up?.id).toBe('north');
  expect(step('north').up).toBeUndefined();
  expect(step('north').across?.id).toBe('south');
  expect(step('south').across?.id).toBe('north');
  expect(step('south').children).toEqual(['son']);
  expect(step('son').up?.id).toBe('south');
  expect(step('loose').up).toBeUndefined();

  const start={id:'parent',spouse:'mate',want:null};
  const turn=(previous:NonNullable<ReturnType<typeof clanTurn>>,out:boolean)=>
    clanTurn(step(previous.to.id),previous.to,previous.trail,{max:1,turns:[1]},1,out);
  const via=turn({to:start,trail:[]},true)!;
  const head=turn(via,true)!;
  const across=turn(head,true)!;
  expect([via.to.id,head.to.id,across.to.id]).toEqual(['slot','north','south']);
  expect(turn(across,true)).toBeUndefined();
  expect(turn(turn(turn(across,false)!,false)!,false)).toEqual({to:start,trail:[]});
});

test('both guest maps keep independent roots and private links, with loose households only in the list', () => {
  const people = Object.fromEntries(['first','second','third','a','b','loose'].map(id=>[id,{id,name:id}]));
  const data = {
    root:'a',guestAncestor:'a',people:{...people,slot:{},privateMate:{}},
    clans:{first:['first'],second:['second'],third:['third'],a:['first'],b:['second'],loose:['first']},
    edges:[['a','slot'],['slot','first'],['b','second']].map(([child,parent])=>({child,parent,role:'отец',status:'verified'})),
    families:[{husband:'a',wife:'b',status:'verified',events:[{type:'marriage',date:'2 MAY 1890'}]},
              {husband:'loose',wife:'privateMate'}],
    unjoined:['loose'],householdCount:1
  };
  const model=buildModel(data);
  expect(model.households).toEqual([['loose','privateMate']]);
  for (const aspect of [.6,3.4]) {
    const ov=buildOverview(model,{aspect})!;
    expect([...ov.pos.keys()].sort()).toEqual(['a','b','first','second','slot','third']);
    expect(ov.marriages).toEqual([{a:'a',b:'b',date:'1890'}]);
  }
  const parents=buildModel({...data, families:[{husband:'a',wife:'b',status:'verified'}]});
  expect(buildOverview(parents)!.marriages).toEqual([]);
});
