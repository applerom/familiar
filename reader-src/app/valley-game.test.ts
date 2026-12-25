import {test,expect} from 'bun:test';
import {act,actions,arrive,canFinish,dawn,enabled,fare,grove,linked,sleep,status,stepWolf,type Act,type Site} from './valley-game';

function follow(hard:boolean,...path:(Site|Act|'night')[]){
 let s=dawn(hard);
 for(const id of path){
  expect(status(s)).toBe('');
  if(id==='night'){s=sleep(s);continue}
  if(actions(s).includes(id as Act)){
   expect(enabled(s,id as Act)).toBe(true);
   s=act(s,id as Act);
  }else{
   expect(s.left>0&&linked(s,s.at,id as Site)&&fare(s,id as Site)<=s.coin).toBe(true);
   s=arrive(s,id as Site);
  }
 }
 return s;
}
test('both glades have a route, and both campaigns can reach the boat',()=>{
 for(const hard of [false,true]){
  const dirs=hard?[-5,-5,1,1,-1,-5,-1,-5]:[-5,-5,1,-5,1,-1,-1,-5];
  expect(dirs.reduce((b,d)=>stepWolf(b,d,hard)!,grove).player).toBe(2);
  const stop=follow(hard,'chapel','mill','work',...(hard?['loaf' as const]:[]),'bog','night',
   'kiln','work','bog','mill','buy','night','chapel','house','wood','trail','raft','sea','night');
  expect(stop.ending).toBe('sea');expect(linked(stop,'raft','house')).toBe(true);
  expect(status(arrive(stop,'house'))).toBe('won');
 }
});
test('a different return bypasses the glade, the last ferry gives a second chance',()=>{
 const way=['chapel','ferry','fair','ferry','night','chapel','mill','bog','kiln','night'] as const;
 for(const run of [follow(false,...way,'raft','home','kiln','bog','mill','night','chapel','house'),
  follow(false,...way,'bog','mill','chapel','ferry','night','chapel','house')]){
  expect(run.ending).toBe('home');expect(status(run)).toBe('won');
 }
 expect(canFinish(follow(false,'night','night'))).toBe(false);
 expect(canFinish(dawn())).toBe(true);
});
