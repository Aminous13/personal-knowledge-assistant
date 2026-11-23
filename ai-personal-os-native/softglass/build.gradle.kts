plugins {
    kotlin("multiplatform")
    id("com.android.kotlin.multiplatform.library")
    id("org.jetbrains.compose")
    kotlin("plugin.compose")
}
val upstream = rootProject.file("vendor/SoftGlass-ec6a3436b63efae8e1e10b85b4b08d4aba79b775/src")
kotlin {
    android { namespace = "com.haooz.softglass"; compileSdk = 37; minSdk = 26 }
    jvm()
    sourceSets {
        commonMain { kotlin.srcDir("$upstream/commonMain/kotlin"); dependencies { implementation(compose.foundation); implementation(compose.ui) } }
        commonTest { kotlin.srcDir("$upstream/commonTest/kotlin"); dependencies { implementation(kotlin("test")); implementation(compose.foundation); implementation(compose.ui) } }
        val skikoMain by creating { kotlin.srcDir("$upstream/skikoMain/kotlin"); dependsOn(commonMain.get()) }
        jvmMain { kotlin.srcDir("$upstream/jvmMain/kotlin"); dependsOn(skikoMain) }
        androidMain { kotlin.srcDir("$upstream/androidMain/kotlin") }
        jvmTest { dependencies { implementation(compose.desktop.currentOs) } }
    }
}
