import {describe,it,expect,vi,beforeEach} from 'vitest';
import {corpus,context,greeting} from '../src/greetings';
import type {Task} from '../src/domain';
const base={id:'a',title:'test',goalId:'g1',priority:'中',date:'2026-11-20',hours:1,status:'todo'} as Task;
beforeEach(()=>{const memory=new Map<string,string>();vi.stubGlobal('localStorage',{getItem:(k:string)=>memory.get(k)||null,setItem:(k:string,v:string)=>memory.set(k,v)});vi.useFakeTimers();vi.setSystemTime(new Date(2026,10,18,9))});
describe('原创情境问候',()=>{
 it('包含七类共49条互不相同语料',()=>{const all=Object.values(corpus).flat();expect(all).toHaveLength(49);expect(new Set(all).size).toBe(49)});
 it('时段、周末和风险选择相应情境',()=>{expect(context([],new Date(2026,10,18,9))).toBe('morning');expect(context([],new Date(2026,10,18,15))).toBe('afternoon');expect(context([],new Date(2026,10,18,21))).toBe('evening');expect(context([],new Date(2026,10,21,9))).toBe('weekend');expect(context([{...base,date:'2026-11-18'}],new Date(2026,10,18,9))).toBe('deadline')});
 it('当天刷新稳定且主动更换后仍保留新句',()=>{const a=greeting([]);expect(greeting([])).toBe(a);const b=greeting([],true);expect(b).not.toBe(a);expect(greeting([])).toBe(b)});
 it('连续换句最近六次不重复',()=>{const samples=Array.from({length:7},()=>greeting([],true));expect(new Set(samples).size).toBe(7)});
 it('跨日重新选择新时段语料',()=>{greeting([]);vi.setSystemTime(new Date(2026,10,19,20));expect(corpus.evening).toContain(greeting([]))});
});
