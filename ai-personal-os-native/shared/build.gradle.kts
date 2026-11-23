plugins {
    kotlin("multiplatform")
    id("com.android.kotlin.multiplatform.library")
    id("org.jetbrains.compose")
    kotlin("plugin.compose")
    kotlin("plugin.serialization")
}
kotlin {
    android { namespace = "local.personalos.shared"; compileSdk = 37; minSdk = 26 }
    jvm()
    sourceSets {
        commonMain.dependencies {
            implementation(project(":softglass"))
            implementation(compose.runtime)
            implementation(compose.foundation)
            implementation(compose.material3)
            implementation(compose.ui)
            implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.9.0")
        }
        commonTest.dependencies { implementation(kotlin("test")) }
        jvmMain.dependencies { implementation(compose.desktop.currentOs) }
    }
}
