import {describe,it,expect} from 'vitest';
import {levelPair,smooth5Vertical,distance} from '../src/softglass/math';
import tokens from '../src/softglass/tokens.json';
describe('SoftGlass upstream parameter and geometry parity',()=>{
 it('retains 13 extracted presets and known upstream row values',()=>{expect(Object.keys(tokens)).toHaveLength(13);expect(tokens.BIONIC_MEDIUM_THIN).toMatchObject({edgeWidth:60,thickness:60,reflectOffset:1000,refractIOR:3,smallBlurRadius:40});expect(tokens.COMMON_SMALL_REGULAR).toMatchObject({edgeWidth:18,thickness:100,reflectOffset:110,smallBlurRadius:8});});
 it('selects the same logarithmic pyramid levels at boundaries',()=>{expect(levelPair(0)).toEqual({a:0,b:0,t:0});expect(levelPair(1.5)).toEqual({a:0,b:1,t:.5});expect(levelPair(3)).toEqual({a:1,b:2,t:0});expect(levelPair(6)).toEqual({a:2,b:3,t:0});expect(levelPair(500)).toEqual({a:6,b:6,t:0});});
 it('preserves smooth5 vertical endpoints and round-rect signed distances',()=>{expect(smooth5Vertical(0)).toBe(0);expect(smooth5Vertical(1)).toBe(1);expect(distance(100,0,100,60,28)).toBe(0);expect(distance(0,0,100,60,28)).toBe(-60);expect(distance(120,0,100,60,28)).toBe(20);});
});
