[app]
title = 扫码了
package.name = saomale
package.domain = com.saomale
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,otf,ttf
version = 1.01
requirements = python3,kivy,pypdf,charset-normalizer==3.3.2
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/icon.png
android.permissions = READ_EXTERNAL_STORAGE,READ_MEDIA_DOCUMENTS,MANAGE_EXTERNAL_STORAGE
android.api = 33
android.sdk = 33
android.minapi = 24
android.archs = arm64-v8a

[buildozer]
log_level = 2
warn_on_root = 0
