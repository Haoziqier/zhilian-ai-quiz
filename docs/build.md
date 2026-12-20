# 客户端打包与发布

普通用户直接看[下载与使用](getting-started.md)。以下步骤面向 Windows x64 维护者。两个客户端共用 static/、server/ 和 eval/sample-questions.json。构建目录为仓库内忽略的 `.work/release`，发布时只选择指定成品。

## Windows

在仓库根目录运行 PowerShell，以干净的 64 位 Python 3.14 环境打包。

```powershell
python -m venv .work/release/pack
$py = ".work/release/pack/Scripts/python.exe"
& $py -m pip install pyinstaller==6.22.3 pypdf==7.4.2
& $py -B -m unittest discover -s tests -v
& $py packaging/windows/build.py
```

生成 Windows-x64.exe 和 Windows-x64.zip。测试时复制成品到新的可写目录，避免把 `data` 记录留在打包目录。EXE 通过浏览器打开回环地址，端口由系统分配，关闭启动窗口可停止服务。Windows 构建不包含商业发行证书。

## Android

打包脚本使用 JDK 17 的 javac、Android SDK 35 的 aapt2、D8、zipalign、apksigner 和 Zig 编译 JNI 桥。以各工具许可允许的方式安装。对照官方发行信息校验下载文件。将下列发行包按表中位置解压，路径相对 `.work/release`。

| 发行包 | 解压后必须存在 |
|---|---|
| [Android 平台 35](https://dl.google.com/android/repository/platform-35_r02.zip) | `platform/android-35/android.jar` |
| [Windows Build Tools 35](https://dl.google.com/android/repository/build-tools_r35_windows.zip) | `build/android-15/aapt2.exe` |
| [CPython 3.14.2 Android ARM64](https://www.python.org/ftp/python/3.14.2/python-3.14.2-aarch64-linux-android.tar.gz) | `aarch64/prefix/lib/libpython3.14.so` |
| [CPython 3.14.2 Android x86_64](https://www.python.org/ftp/python/3.14.2/python-3.14.2-x86_64-linux-android.tar.gz) | `x86_64/prefix/lib/libpython3.14.so` |

设置 `JAVA_HOME` 指向 JDK 17。沿用上面创建的环境，准备自己的签名库。将 `ZL_KEYSTORE` 设为仓库外的单私钥 PKCS12 文件路径，通过本地机密管理工具向当前进程注入 `ZL_SIGN_PASS`。签名文件、口令、真实课程和应用数据均不纳入版本控制。

```powershell
& $py -m pip install ziglang==0.14.1 certifi==2026.11.20
& $py packaging/android/build.py
```

生成 Android.apk，最低 API 28，目标 API 35。只申请联网权限供可选模型使用。调用系统文档选择器导入文件、目录或导出备份。WebView 仅服务随包资源，Java 工作线程通过 JNI 调用本机 Python，不需要桌面服务。使用自有签名的分支无法覆盖安装其他签名的 APK，建议修改应用标识。发布更新时沿用原签名并递增 versionCode。

## 发布前检查

1. 检查 Git 文件清单、打包内容与许可证。仅分发自编样例。Python 与 pypdf 的许可证随包提供，安卓包内含 certifi 许可。
2. 将 EXE 和 ZIP 分别从空目录启动，验证导入、示例答题、勾选部分错题、原文、导入导出去重、关闭与重开。
3. 执行 apksigner verify，检查 ABI 和清单。在可丢弃的模拟器中测试安装、系统文件选择器、多文件目录、作答、导出、覆盖安装及复练。用真实 ARM64 手机补充兼容性验收。
4. 对指定三个成品计算 SHA-256，先上传草稿，核对版本、下载文件名与签名，再发布。不要打包整个工作目录。
