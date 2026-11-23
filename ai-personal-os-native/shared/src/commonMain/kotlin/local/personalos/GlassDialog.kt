package local.personalos

import androidx.compose.foundation.layout.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.material3.LocalContentColor
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

@Composable fun GlassDialog(
    onDismissRequest:()->Unit,
    title:@Composable ()->Unit,
    text:@Composable ()->Unit,
    confirmButton:@Composable ()->Unit,
    dismissButton:(@Composable ()->Unit)?=null,
) {
    Dialog(onDismissRequest=onDismissRequest,properties=DialogProperties(usePlatformDefaultWidth=false)) {
        CompositionLocalProvider(LocalContentColor provides Ink) {
        GlassSurface(Modifier.padding(20.dp).widthIn(max=560.dp).fillMaxWidth()) {
            title()
            Spacer(Modifier.height(18.dp))
            text()
            Spacer(Modifier.height(18.dp))
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.End) { dismissButton?.invoke();Spacer(Modifier.width(12.dp));confirmButton() }
        }
        }
    }
}
