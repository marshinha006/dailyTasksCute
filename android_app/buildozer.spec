[app]
title = Daily Tasks
package.name = dailytasks
package.domain = org.juvia

source.dir = .
source.include_exts = py,json,png,jpg,kv

version = 0.1.0
requirements = python3,kivy,requests,urllib3,certifi,charset-normalizer,idna

orientation = portrait
fullscreen = 0

android.permissions = INTERNET
android.api = 35
android.minapi = 23

[buildozer]
log_level = 2
warn_on_root = 1
