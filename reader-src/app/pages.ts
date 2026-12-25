// Everything beyond the drawing and its controls can arrive after the first two frames.
import './pages.css';
export {GuestResearch} from './guest-research';
export {default as PersonPanel} from './tree/person-panel';
export {default as Families} from './families';
export {default as Stories,storyUpdates} from './stories';
export {default as WorldMap,worldText} from './world-map';
export {FeedViewer} from './feed';
export {default as Lightbox} from './tree/lightbox';
export {default as Papers,PaperView,collectPapers} from './papers';

import {installTerms} from './tree/kinship';
import {terms as ru} from '../../regions/ru/kinship.json?terms';
import {terms as pl} from '../../regions/pl/kinship.json?terms';
import {terms as en} from '../../regions/demo-english/kinship.json?terms';
installTerms({ru,pl,en});
