<script setup lang="ts">
import { computed } from 'vue'
import { NConfigProvider,NDialogProvider,NMessageProvider,zhCN,dateZhCN,type GlobalThemeOverrides } from 'naive-ui'
import AppShell from './components/AppShell.vue'
import {visibleAppearance} from './appearance'
const theme=computed<GlobalThemeOverrides>(()=>{
  const id=visibleAppearance.value.theme,light=id!=='glass',bold=id==='bold'
  const ink=light?'#211e19':'#F1F0F5',muted=light?'#70685d':'#BDBAC9'
  const surface=light?(bold?'#fffef5':'#fffaf3'):'#36353F',input=light?'#fffdf8':'rgba(255,255,255,0.07)'
  const accent=light?(bold?'#29251c':'#a85232'):'#6675D6'
  return {common:{primaryColor:accent,primaryColorHover:light?'#865032':'#7885df',primaryColorPressed:light?'#583621':'#5362c1',
    textColor1:ink,textColor2:ink,textColor3:muted,placeholderColor:muted,
    borderColor:light?(bold?'#24211b':'#ddd1bf'):'rgba(255,255,255,0.15)',dividerColor:light?'#dfd6c7':'rgba(255,255,255,0.1)',
    popoverColor:surface,cardColor:surface,modalColor:surface,bodyColor:light?'#faf6ee':'#24232C',inputColor:input,
    railColor:light?'#e5dccc':'rgba(255,255,255,0.13)',fontSize:'13px',fontSizeSmall:'12px',borderRadius:bold?'3px':'12px',heightMedium:'38px',fontFamily:'Inter, "Microsoft YaHei", sans-serif'},
    Input:{color:input,colorFocus:input},Select:{peers:{InternalSelection:{color:input}}},
    Drawer:{titleFontSize:'16px',bodyPadding:'24px',footerPadding:'16px 24px'}}
})
</script>
<template><NConfigProvider :theme-overrides="theme" :locale="zhCN" :date-locale="dateZhCN"><NDialogProvider><NMessageProvider><AppShell /></NMessageProvider></NDialogProvider></NConfigProvider></template>
