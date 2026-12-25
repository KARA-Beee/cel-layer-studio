# Cel Layer Studio ｜ ウェビナー実習

最初のゴールは、図形が三角形から六角形へ変わる8秒の縦動画。次に強調字幕を自分の言葉に替えます。APIキー、音声、ブラウザーは最初の実習には不要です。Windows の PowerShell を例にし、macOS のターミナル（zsh）の手順は各節の後半に並べます。

## 展開する前に

**講師配布の教材ZIPは、展開前に必ずSHA-256を照合します。** 講義資料などZIPとは別の信頼できる経路で案内された64桁の値を使います。値が届いていない場合は展開せず、講師に確認してください。ダウンロード先で以下を実行します。ファイル名が違う場合は読み替えます。GitHub のソースZIPは対象外です。

~~~powershell
$expected = (Read-Host "講師が案内したSHA-256（64桁のみ）").Trim()
$actual = (Get-FileHash -Algorithm SHA256 -LiteralPath .\Cel-Layer-Studio-Webinar.zip -ErrorAction Stop).Hash
if ($expected -notmatch '^[0-9a-fA-F]{64}$' -or $actual -ne $expected) {
    throw "照合失敗。展開せず講師に確認してください。"
} else {
    Write-Output "一致しました。照合したZIPを展開できます。"
}
~~~

macOS では、ダウンロードしたフォルダへ移動してから、ターミナルで次を実行します。`shasum -a 256` の出力の先頭64桁が実際の値です。

~~~sh
(
printf "講師が案内したSHA-256（64桁のみ）: "
read -r expected
expected=$(printf "%s" "$expected" | tr -d '[:space:]' | tr 'A-F' 'a-f')
actual=$(shasum -a 256 ./Cel-Layer-Studio-Webinar.zip | awk '{print $1}')
if ! printf "%s" "$expected" | grep -Eq '^[0-9a-f]{64}$' || [ "$actual" != "$expected" ]; then
    echo "照合失敗。展開せず講師に確認してください。"
    exit 1
else
    echo "一致しました。照合したZIPを展開できます。"
fi
)
~~~

外側の `( )` はサブシェルです。照合に失敗すると終了コードは 1 になりますが、貼り付けたターミナルのウィンドウは閉じません。終了コードは `echo $?` で確認できます。

一致しない場合や、実習中に認証情報や管理者権限を求められた場合は中断し、講師に確認してください。AIエディターで開く必要はありません。

## 開始前

1. 教材ZIPを展開し、produce.py と同じ階層で PowerShell（macOS ではターミナル）を開きます。GitHub版でも同じ手順です。教材版にはマリンスノーの作品素材がありません。
2. Python 3.11以降、FFmpeg（libx264 を含むもの）、日本語フォントを用意します。必要なら python を py -3 に読み替えてください。
3. 以下を一行ずつ実行します。依存ライブラリの取得時はインターネット接続が必要です。

~~~powershell
python --version
ffmpeg -version
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py verify_vendor.py
~~~

macOS では、Homebrew で Python と FFmpeg を用意できます。ターミナルで次を一行ずつ実行します。

~~~sh
brew install python ffmpeg
python3 --version
ffmpeg -version
python3 -m venv .venv
py=".venv/bin/python"
"$py" -m pip install -r requirements.txt
"$py" verify_vendor.py
~~~

## まず絵を確認する

~~~powershell
$lesson = "templates/explainer_short"
& $py produce.py preview --score "$lesson/score.tsv" --cells "$lesson/layout.json"
~~~

macOS:

~~~sh
lesson="templates/explainer_short"
"$py" produce.py preview --score "$lesson/score.tsv" --cells "$lesson/layout.json"
~~~

build/v51/preview.jpg に4場面が並びます。日本語が四角になる場合は、日本語を含む手元のフォントを --font に指定します。macOS ではヒラギノ角ゴシックなどを自動で探します。

## 動画を書き出す

~~~powershell
& $py produce.py render --silent --score "$lesson/score.tsv" --cells "$lesson/layout.json" --fps 30
~~~

macOS:

~~~sh
"$py" produce.py render --silent --score "$lesson/score.tsv" --cells "$lesson/layout.json" --fps 30
~~~

build/v51/snow51-silent.mp4 が無音の8秒動画です。snow51 は共通の出力名です。次の書き出し前にファイルを別名で保存しておきましょう。

## 一か所だけ変えてみる

templates/explainer_short をフォルダごと別名で複製し、変数 $lesson（macOS では lesson）を新しいフォルダに変更します。score.tsv を UTF-8 のタブ区切りのまま開き、最初の行の lead を「この図形、辺は？」、hit を「３本！」に変更します。列名と区切りのタブを残します。プレビューと書き出しを繰り返し、画面で変化を確認してください。

- text は全文、reading は読み上げ用、lead と hit は画面の強調字幕です。無音の実習で画面を変えるのは後ろの2列です。
- start と end は30分の1秒単位。0から60は2秒。60fpsで出力しても台本の数値は変えません。
- 各発話と layout.json の各ショットを同じ順番で対応させます。出力を比べるときは、同じ台本で画像やカメラだけを替えます。

## 次に試せること

- templates/two_char_short で二人の掛け合いを試せます。$lesson（macOS では lesson）を変えて同じコマンドを実行します。
- 録音済みの声を入れる場合は --silent を --audio "voice.wav" に置き換えます。公開に使える素材を用意してください。
- templates/overlay_short は6秒の追加実習です。Chrome または Chromium がある環境で、次のコマンドを実行します。ブラウザーを起動できない場合も最初の2教材は使えます。

~~~powershell
& $py produce.py render --silent --cells templates/overlay_short/layout.json --score templates/overlay_short/score.tsv --fps 60 --overlay-render
~~~

macOS では、アプリケーションフォルダの Google Chrome、Chromium、Microsoft Edge を自動で探します。

~~~sh
"$py" produce.py render --silent --cells templates/overlay_short/layout.json --score templates/overlay_short/score.tsv --fps 60 --overlay-render
~~~

検証エラーが出たら SHA256SUMS を書き換えず、新しい配布物を別の場所へ展開してください。ffmpeg が見つからない場合は PATH を確認し、PowerShell またはターミナルを開き直してください。新しい画面では $py と $lesson（macOS では py と lesson）を設定し直します。

## 利用条件

自作コード、手順書と教材テンプレートは MIT License。配布時は LICENSE と NOTICE.md、および同梱ライブラリのライセンスを残してください。マリンスノー作品素材は MIT の対象外です。詳細はリポジトリの NOTICE.md を参照してください。
