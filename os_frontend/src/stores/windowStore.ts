import { create } from 'zustand';

export type Layout = 'floating' | 'maximized' | 'left' | 'right';
type Size = {width: number; height: number};
type Bounds = Size & {x: number; y: number};
export interface OpenWindowConfig {
  title: string;
  component: 'Settings' | 'FileViewer';
  props?: {path?: string; isDirectory?: boolean};
  width?: number;
  height?: number;
}
export interface WindowState {
  id: string;
  title: string;
  component: OpenWindowConfig['component'];
  props: NonNullable<OpenWindowConfig['props']>;
  floating: Bounds;
  layout: Layout;
  beforeMaximize: Exclude<Layout,'maximized'>;
  minimized: boolean;
}
interface DesktopState {
  windows: Record<string, WindowState>;
  stack: string[];
  host: Size;
}
interface WindowStore extends DesktopState {
  setHost: (width: number, height: number) => void;
  open: (id: string, config: OpenWindowConfig) => void;
  close: (id: string) => void;
  activate: (id: string) => void;
  minimize: (id: string) => void;
  arrange: (id: string, layout: Layout) => void;
  move: (id: string, x: number, y: number) => void;
  resize: (id: string, width: number, height: number) => void;
  rememberSize: (id: string) => void;
}
function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, Number.isFinite(value) ? value : min));
}
function fit(rect: Bounds, host: Size): Bounds {
  const width = clamp(rect.width, Math.min(320, host.width), host.width);
  const height = clamp(rect.height, Math.min(200, host.height), host.height);
  return {width, height, x: clamp(rect.x, 0, host.width-width), y: clamp(rect.y, 0, host.height-height)};
}
export function compactDesktop(host: Size) { return host.width < 680; }
export function boundsFor(win: WindowState, host: Size): Bounds {
  if (compactDesktop(host) || win.layout === 'maximized') return {x:0, y:0, ...host};
  if (win.layout === 'floating') return fit(win.floating, host);
  const half = Math.floor(host.width/2);
  return {x: win.layout === 'left' ? 0 : half, y:0, width:win.layout === 'left' ? half : host.width-half, height:host.height};
}
export function activeWindow(state: DesktopState): string | undefined {
  for (let i = state.stack.length-1; i >= 0; i--) {
    if (!state.windows[state.stack[i]].minimized) return state.stack[i];
  }
}
function raise(stack: string[], id: string) {
  return stack[stack.length-1] === id ? stack : [...stack.filter(key=>key!==id), id];
}
function activate(state: DesktopState, id: string) {
  const win = state.windows[id];
  if (!win) return state;
  const stack = raise(state.stack,id);
  if (!win.minimized) return stack === state.stack ? state : {stack};
  return {stack, windows:{...state.windows,[id]:{...win,minimized:false}}};
}
function changeBounds(state: DesktopState, id: string, change: Partial<Bounds>) {
  const win = state.windows[id];
  if (!win || win.minimized || win.layout !== 'floating' || compactDesktop(state.host)) return state;
  const old = boundsFor(win,state.host);
  const rect = {...old, ...change};
  if (change.width !== undefined) rect.width = Math.min(rect.width,state.host.width-old.x);
  if (change.height !== undefined) rect.height = Math.min(rect.height,state.host.height-old.y);
  const floating = fit(rect,state.host);
  if (floating.x===old.x && floating.y===old.y && floating.width===old.width && floating.height===old.height) return state;
  return {windows:{...state.windows,[id]:{...win,floating}}};
}

function preferredSize(component: OpenWindowConfig['component']): Size {
  const fallback = {width:640, height:component==='Settings' ? 560 : 480};
  try {
    const size: unknown = JSON.parse(localStorage.getItem('llmos.utility-size.'+component) ?? 'null');
    if (Array.isArray(size) && size.length===2 && size.every(n=>Number.isSafeInteger(n) && n>0))
      return {width:size[0],height:size[1]};
  } catch { /* Storage can be unavailable in a restricted browser profile. */ }
  return fallback;
}
export const useWindowStore = create<WindowStore>((set,get) => ({
  windows:{}, stack:[], host:{width:960,height:640},
  setHost: (width,height) => set(state=>{
    if (!Number.isFinite(width) || !Number.isFinite(height) || width<1 || height<1) return state;
    if (state.host.width===width && state.host.height===height) return state;
    return {host:{width,height}};
  }),
  open: (id,config) => set(state=>{
    if (state.windows[id]) return activate(state,id);
    const preferred = preferredSize(config.component);
    const width = config.width ?? preferred.width;
    const height = config.height ?? preferred.height;
    const offset = (state.stack.length % 6)*24;
    const win: WindowState = {id, title:config.title, component:config.component, props:config.props ?? {},
      minimized:false, layout:'floating', beforeMaximize:'floating', floating:{x:24+offset,y:20+offset,width,height}};
    return {windows:{...state.windows,[id]:win},stack:[...state.stack,id]};
  }),
  close: id => set(state=>{
    if (!state.windows[id]) return state;
    const windows = {...state.windows};
    delete windows[id];
    return {windows, stack:state.stack.filter(key=>key!==id)};
  }),
  activate: id => set(state=>activate(state,id)),
  minimize: id => set(state=>{
    const win = state.windows[id];
    return !win || win.minimized ? state : {windows:{...state.windows,[id]:{...win,minimized:true}}};
  }),
  arrange: (id,layout) => set(state=>{
    const win = state.windows[id];
    if (!win || win.minimized || win.layout===layout) return state;
    return {stack:raise(state.stack,id),windows:{...state.windows,[id]:{...win,layout,beforeMaximize:layout==='maximized' && win.layout!=='maximized' ? win.layout : win.beforeMaximize}}};
  }),
  rememberSize: id => {
    const {windows,host}=get();
    const win=windows[id];
    if (!win || win.layout!=='floating' || compactDesktop(host)) return;
    const {width,height}=boundsFor(win,host);
    try {localStorage.setItem('llmos.utility-size.'+win.component,JSON.stringify([Math.round(width),Math.round(height)]));}
    catch { /* Geometry still works for this session. */ }
  },
  move: (id,x,y) => set(state=>changeBounds(state,id,{x,y})),
  resize: (id,width,height) => set(state=>changeBounds(state,id,{width,height})),
}));
