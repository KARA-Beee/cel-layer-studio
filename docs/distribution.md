# 講師用 ｜ 教材ZIPを配布する

1. [変更の確認](../CONTRIBUTING.md)を終えたコミットから新しい作業コピーを用意します。作品制作中のフォルダは使いません。配布対象は scripts/webinar_zip.py の一覧で管理します。
2. リポジトリ直下で実行します。

~~~powershell
git rev-parse HEAD
python verify_vendor.py
python scripts/webinar_zip.py
Get-FileHash -Algorithm SHA256 build/Cel-Layer-Studio-Webinar.zip
~~~

3. build/Cel-Layer-Studio-Webinar.sha256.txt が同時に生成されます。上のコマンドで再計算した値と先頭64桁が一致した場合のみ、空のフォルダに展開します。SECURITY.md、LICENSE、NOTICE.md、第三者ライセンスを確認し、assets/、制作物、秘密情報、個人設定がないことを確認します。展開先の README.md どおりに4場面と8秒の無音MP4を確認します。
4. 配布した現物のファイル名・コミット・SHA-256を記録し、受講者には講義資料など別経路でハッシュを伝えます。配布案内に[照合手順](webinar.md#展開する前に)も掲載し、未照合・不一致時には展開しないよう案内してください。再圧縮で値が変わる場合があります。GitHub のソースZIPには流用できません。

配布後に異常が分かったら配布を止め、対象の版と利用停止の案内を受講者に伝えます。[安全上の対応](../SECURITY.md)に従い、再確認した版に差し替えます。
