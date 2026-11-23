pluginManagement { repositories { maven("https://maven.aliyun.com/repository/google"); maven("https://maven.aliyun.com/repository/gradle-plugin"); maven("https://maven.aliyun.com/repository/public"); google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { maven("https://maven.aliyun.com/repository/google"); maven("https://maven.aliyun.com/repository/public"); google(); mavenCentral() } }
rootProject.name = "PersonalOS"
include(":softglass", ":shared", ":desktop", ":androidApp")
include(":backend-android")
project(":backend-android").projectDir = file("../android-backend/backend-android")
