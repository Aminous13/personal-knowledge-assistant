import { onMounted, onBeforeUnmount, type ObjectDirective } from 'vue';
import {SoftGlassRenderer} from './softglass/renderer';
import type {Options as GlassOptions} from './softglass/math';
type GlassSurface=SoftGlassRenderer;
const glass=(el:HTMLElement,options:GlassOptions)=>new SoftGlassRenderer(el,options);

// SoftGlass static-wallpaper WebGL adaptation; source and license are vendored.
const material: GlassOptions = { radius: 24, mode: 'FROSTED', preset: 'COMMON_SMALL_REGULAR', fill: '#24242b' };
const instances = new WeakMap<HTMLElement, GlassSurface>();
export const liquidGlass: ObjectDirective<HTMLElement, GlassOptions | undefined> = {
  mounted(el, binding) { instances.set(el, glass(el, { ...material, ...binding.value })); },
  updated(el, binding) { instances.get(el)?.set({ ...material, ...binding.value }); },
  beforeUnmount(el) { instances.get(el)?.destroy(); instances.delete(el); },
};

// Naive UI teleports overlays outside the app. Enhance those existing surfaces
// while retaining its focus management, keyboard behavior and form logic.
export function useGlassOverlays() {
  const overlays = new Map<HTMLElement, GlassSurface>();
  let observer: MutationObserver | undefined;
  let frame = 0;
  const scan = () => {
    frame = 0;
    for (const [el, surface] of overlays) {
      if (!el.isConnected) { surface.destroy(); overlays.delete(el); }
    }
    document.querySelectorAll<HTMLElement>('.n-drawer, .n-dialog, .n-modal.n-card:not(.ka-dialog)').forEach(el => {
      if (!overlays.has(el)) {
        el.classList.add('liquid-overlay');
        overlays.set(el, glass(el, { ...material, radius: el.classList.contains('n-drawer') ? 24 : 22 }));
      }
    });
  };
  onMounted(() => {
    observer = new MutationObserver(() => { if (!frame) frame = requestAnimationFrame(scan); });
    observer.observe(document.body, { childList: true, subtree: true });
    scan();
  });
  onBeforeUnmount(() => {
    observer?.disconnect(); cancelAnimationFrame(frame);
    overlays.forEach(surface => surface.destroy()); overlays.clear();
  });
}
