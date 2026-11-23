<script setup lang="ts">
import { NConfigProvider, NDialogProvider, NMessageProvider, zhCN, dateZhCN, type GlobalThemeOverrides } from 'naive-ui';
import AppShell from './components/AppShell.vue';
const theme: GlobalThemeOverrides = {
  common: {
    primaryColor: '#6675D6', primaryColorHover: '#7885df', primaryColorPressed: '#5362c1',
    textColor1: '#F1F0F5', textColor2: '#DFDEE7', textColor3: '#BDBAC9',
    placeholderColor: '#AAA7B6', borderColor: 'rgba(255,255,255,0.15)', dividerColor: 'rgba(255,255,255,0.1)', popoverColor: '#36353F', cardColor: '#36353F', modalColor: '#36353F', bodyColor: '#24232C', inputColor: 'rgba(255,255,255,0.07)',
    railColor: 'rgba(255,255,255,0.13)', fontSize: '13px', fontSizeSmall: '12px', borderRadius: '12px',
    heightMedium: '32px', fontFamily: 'Inter, "Microsoft YaHei", sans-serif',
  },
  Input: { color: 'rgba(255,255,255,0.07)', colorFocus: 'rgba(255,255,255,0.1)' },
  Select: { peers: { InternalSelection: { color: 'rgba(255,255,255,0.07)' } } },
  Drawer: { titleFontSize: '16px', bodyPadding: '24px', footerPadding: '16px 24px' },
};
</script>
<template><NConfigProvider :theme-overrides="theme" :locale="zhCN" :date-locale="dateZhCN"><NDialogProvider><NMessageProvider><AppShell /></NMessageProvider></NDialogProvider></NConfigProvider></template>
