pluginManagement {
    plugins { id("com.android.library") version "8.13.2" }
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "AI Personal OS Android Backend"
include(":backend-android")
