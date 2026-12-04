#!/bin/sh
set -e
cd "$(dirname "$0")"
JDK="/c/Program Files/Java/jdk-26.0.1/bin"
rm -rf build && mkdir -p build/classes
"$JDK/javac" --release 25 -d build/classes src/pp/netrec/*.java
printf 'Premain-Class: pp.netrec.NetRec\n' > build/manifest.txt
"$JDK/jar" cfm build/netrec.jar build/manifest.txt -C build/classes .
echo built build/netrec.jar
