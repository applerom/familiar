import {expect,test} from 'bun:test';
import {join,joinCards} from './parts';

test('what arrives later stands in the rows the tree was made from',()=>{
 const edge={child:'b',parent:'a'},arms={sign:{asset:'/s.png'}};
 const data:any={people:{a:{facts:[{status:'export'}]}},edges:[edge],feeds:[{id:'f',chapters:[{keepsakes:[arms]}]}],sources:{s:{kind:'record'}}};
 joinCards(data,{graph:'1',people:{a:{facts:[{text:'A ferryman'}],story:'Told'}},edges:[{basis:'One household'}],feeds:[{id:'f',chapters:[{id:'one'}]}]});
 joinCards(data,{graph:'1',sources:{r:{title:'First'},s:{title:'Second'}}});
 expect(data.people.a).toEqual({facts:[{status:'export',text:'A ferryman'}],story:'Told'});
 expect(edge).toEqual({child:'b',parent:'a',basis:'One household'} as any);
 expect(Object.keys(data.sources)).toEqual(['r','s']);
 join(data.feeds[0].chapters,[{text:'A long night'}]);
 expect(data.feeds).toEqual([{id:'f',chapters:[{id:'one',text:'A long night'}]}]);
 expect(data.graph).toBeUndefined();
});
