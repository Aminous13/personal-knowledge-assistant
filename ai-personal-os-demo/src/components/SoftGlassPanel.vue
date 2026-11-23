<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount,watch} from 'vue';
import {SoftGlassRenderer} from '../softglass/renderer';
import type {Mode} from '../softglass/math';
const props=withDefaults(defineProps<{radius?:number;preset?:string;mode?:Mode;blur?:number;diagnostic?:boolean;fill?:string}>(),{radius:28,preset:'Default',mode:'SOFT'});
const host=ref<HTMLElement|null>(null);let renderer:SoftGlassRenderer|undefined;
onMounted(()=>{renderer=new SoftGlassRenderer(host.value!,props)});watch(()=>({...props}),v=>renderer?.set(v));onBeforeUnmount(()=>renderer?.destroy());
</script>
<template><section ref="host" class="softglass-panel" :style="{borderRadius:radius+'px'}"><slot/></section></template>
