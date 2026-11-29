import {defineConfig} from 'vite';
import vue from '@vitejs/plugin-vue';
export default defineConfig({plugins:[vue()],build:{rollupOptions:{output:{manualChunks(id){if(id.includes('node_modules')){if(id.includes('pdfjs-dist'))return 'pdf';if(id.includes('naive-ui')||id.includes('vueuc')||id.includes('css-render')||id.includes('vooks')||id.includes('seemly'))return 'ui';return 'vendor'}}}}}});
