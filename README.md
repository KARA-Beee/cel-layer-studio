# セルレイヤー式｜一枚の絵から動く教材と雑学ショートを作る

画像生成で用意した原画を背景、生き物、光、文字などに分け、コードで動きと重ね順を決める映像制作の実験記録です。動画生成AIを使わず、同じ絵や音声で演出を変えて比較できます。

![マリンスノーの導入、粒の立体図、二つの粒の追跡、海底への到着](docs/frames.png)

## 作例『深海に降る、白い雪。』

| 版 | 尺 | 見比べるポイント |
|---|---:|---|
| [第1稿](docs/v1.jpg) | 15秒 | 魚群とクラゲ、浮遊物、拡大図で一粒の正体を説明 |
| [第2稿](docs/v2.jpg) | 15秒 | 同じ音声に、探査艇、捕食、回転ソナー、タコ探しを重ねる |
| [第3稿](docs/v3.jpg) | 約71秒 | 18カット。3Dの模式図と動く字幕を加え、二粒の行き先を追う |

各リンクは絵コンテ形式のプレビューです。リポジトリには描画コード、AI生成の美術素材、読み上げ台本が入っています。音声と完成動画は手元で作れます。

- [制作手順と演出の判断](docs/method.md) — ウェビナーから縦型ショートへの展開、レイヤー分解、視線、字幕、3D
- [次の一本を設計するテンプレート](docs/storyboard.md) — カットごとの秒数、主役と脇の芝居、検証項目

## 最初の一枚を出す

日本語版WindowsのPowerShellで、リポジトリ直下から実行します。Python 3.11以降を想定。プレビューに音声、APIキー、FFmpegは不要です。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe render.py v3 preview
~~~

生成先は [build](#出力先) 内の **v3.jpg** です。まずはプレビューで文字の重なりや構図を確認してください。

描画には Windows の Meiryo Bold、游明朝 Demibold、游ゴシック Bold、BIZ UDゴシック Bold、Arial Bold を使います。フォントファイルは同梱していません。フォントの場所は環境変数 CEL_FONT_DIR で指定できます。必要なファイル名は scenes.py の font、title、letters を参照してください。

## 動画を書き出す

FFmpegのコマンドをPATHから呼べるようにします。libx264・AACとloudnormが必要です。まず無音で冒頭3秒を確認できます。

~~~powershell
ffmpeg -version
.\.venv\Scripts\python.exe render.py v3 render --silent --seconds 3
~~~

### 第3稿を音声付きで作る

Windowsの日本語音声 Microsoft Sayaka が必要です。ローカルで読み上げ、音声の長さからカットの境界とSRTを計算します。

~~~powershell
powershell.exe -NoProfile -File scripts/voice.ps1 long
.\.venv\Scripts\python.exe render.py v3 mix
.\.venv\Scripts\python.exe render.py v3 render
~~~

### 第1稿と第2稿を同じ条件で比べる

~~~powershell
powershell.exe -NoProfile -File scripts/voice.ps1 short
.\.venv\Scripts\python.exe render.py v1 mix
.\.venv\Scripts\python.exe render.py v1 render
.\.venv\Scripts\python.exe render.py v2 render
~~~

### 出力先

- build/v1.mp4、v2.mp4、v3.mp4 は縦1080×1920、30fps。短尺テストには -clip、無音版には -silent が付きます。
- build/short は第1稿と第2稿共通の音声、build/long は第3稿の音声、cuts.npy、subtitles.srt を保存します。
- build/ はGit管理外です。mix と render は同名出力を更新します。残す版は実行前に別名で保存してください。

### 声や台本を替える

音声生成スクリプトは番号付きWAVが残っている場合に停止します。録り直す前に既存ファイルを退避してください。自前音声を使う場合は voice.ps1 を省略し、22,050Hz、16bit PCM、モノラルのWAVを0.wavから順に置いて mix から実行します。現在の作例では仮音声用に読み上げ速度と音高を調整しています。別の声を使うときは mix.py の再生レートも確認してください。

短編は4行・15秒固定、長編は18行・音声連動です。長編の各カット内にも秒単位の演出があるため、尺を大きく変えたら再確認してください。画面の強調字幕は scenes.py の words、読み上げは assets/long.txt で別々に編集します。

## 公開範囲と出典

このリポジトリはマリンスノーの3稿を動かす作例です。講師キャラクターの制作は技法のみ記録しました。個人のAPIキー、社内素材、有料の音声データは含みません。公開・配布前に利用する画像、フォント、音声の条件を確認してください。

科学解説の参考資料は [NOAA Ocean Service — What is marine snow?](https://oceanservice.noaa.gov/facts/marinesnow.html) です。画面内の生物、粒の大きさや動き、回転図は説明のための演出です。計測器風の表示は実測値を表しません。
