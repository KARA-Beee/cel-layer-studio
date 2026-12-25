# Cel Layer Studio

**台本のひと言に合わせて、図形と字幕を動かそう。**<br />
背景・図形・文字を別々に重ね、Python と FFmpeg で縦型動画に仕上げます。最初の実習は動画生成AIもAPIキーも不要です。

[**▶ 8秒の動画を作る**](docs/webinar.md)　｜　[作例と制作ノート](docs/production.md)　｜　[講師の方へ](docs/distribution.md)　｜　[安全に使う](SECURITY.md)

[![実習の完成イメージ。三角形から六角形まで、2秒ごとに図形と辺の数が変わる4場面](docs/webinar-preview.jpg)](docs/webinar.md)

### ウェビナーに参加する方へ

1. **教材を開く**　講師配布の教材ZIPは[展開前のSHA-256照合](docs/webinar.md#展開する前に)が必須です。一致したら展開し、中の README.md を開きます。GitHub から始める場合は、このページの **Code → Download ZIP** で取得し、[実習ガイド](docs/webinar.md)へ進みます。
2. **4場面を確認する**　Windows の PowerShell でプレビューを作ります。上の画像と見比べてみましょう。
3. **字幕を変えてみる**　最初の「三本」を「３本！」に変更して、8秒の無音MP4を書き出します。

必要なものは Python 3.11 以降、FFmpeg（libx264）、日本語フォントです。初回のライブラリ取得にはネット接続が必要です。**AIエディターを使う場合は、フォルダを信頼する前に[設定ファイルを確認](SECURITY.md)してください。**

### 次に何を作る？

| 作りたいもの | 最初に見るファイル | 変えてみるところ |
| --- | --- | --- |
| 図形のクイズ | [4行の台本](templates/explainer_short/score.tsv) | lead を問い、hit を答えにする |
| 二人の掛け合い | [会話テンプレート](templates/two_char_short/) | 話者に合わせてカメラを寄せる |
| 数字が動く解説 | [図解テンプレート](templates/overlay_short/) | 数値や強調色を替える |
| 雑学ショート | [マリンスノー制作記録](docs/research.md) | 36発話の間に演出をどう挟むかを見る |

自作コード・手順書・教材テンプレートは [MIT License](LICENSE) です。**マリンスノーの作品素材はMIT対象外**です。[利用条件と第三者ライブラリ](NOTICE.md)をご確認ください。

[開発に参加する](CONTRIBUTING.md)　／　[セキュリティ上の問題を報告する](SECURITY.md)

---

<details>
<summary><strong>制作資料を開く　｜　マリンスノー全5稿・字幕・カメラ・音声付きの書き出し</strong></summary>


## マリンスノーの制作記録

**作品の手順は [第5.1稿の作り方と別題材への応用](docs/production.md) へ。** [36発話の編集表](assets/score.tsv) と [制作記録](docs/research.md) で、どの言葉にどんな動きを合わせたか追えます。

[![第5.1稿の36発話を左上から順に表示](docs/v51.jpg)](docs/v51.jpg)

## Phase 4 の強調字幕と動く図解

`rich_subtitle` は白縁の字幕、`prop_tag` は吊り札、`prop_note` はメモ、`prop_badge` は真鍮枠の見出し、`comic_burst` は吹き出しです。数の変化は `odometer_counter`、温度の比較は `thermometer_gauge`、計算過程は `cpu_formula` で見せられます。

~~~sh
python3 overlays.py render --preset rich_subtitle --lead "温度の差" --hit "外は[[warm:熱い]]のに中は[[cool:冷たい]]" --fps 60 --out build/subtitle
~~~

`[[accent:語]]`、`[[em:語]]`、`[[cool:語]]`、`[[warm:語]]` で部分的に強調できます。layout.json の各ショットに `overlays` 配列を置くと、複数の図解を重ねられます。`z_order` でセルとの前後関係、`depth` でカメラへの追従、`x`、`y`、`scale`、`rotation` で位置、大きさ、傾きを調整します。[設定例と各プリセットの項目](docs/production.md#phase-4-の強調字幕と動く図解)も参照してください。生成環境と手順は次の Phase 3 と共通です。

## Phase 3 のアニメーション字幕を試す

[6秒の図形クイズ](templates/overlay_short/) で、一文字ずつ弾む字幕、手描きの下線、問いから答えへの文字変形を試せます。Linux は Chrome または Chromium、Windows は Edge または Chrome、macOS はアプリケーションフォルダの Google Chrome、Chromium、Microsoft Edge と、日本語フォントを用意してください。自動検出できない場合は環境変数 `CEL_BROWSER_PATH` に実行ファイルを指定します。Windows では必要に応じて `python3` を `python` に読み替えてください。

~~~sh
python3 verify_vendor.py
python3 produce.py render --silent --cells templates/overlay_short/layout.json --score templates/overlay_short/score.tsv --fps 60 --overlay-render
~~~

同梱の JavaScript を SHA-256 で検査し、127.0.0.1 限定のサーバーと CSP、通信制限を使って透過 PNG を生成します。通常の制作と PNG の再利用にはブラウザーは不要です。[設定・安全対策・キャッシュの使い方](docs/production.md#phase-3-のアニメーション字幕)を参照してください。

## Phase 2 を8秒の作例で試す

[二人の掛け合い](templates/two_char_short/) と [図解ショート](templates/explainer_short/) は、各4発話の台本と透過PNG付きです。下記の環境を準備したら、リポジトリ直下で実行してください。各コマンドは build/v51/preview.jpg を上書きします。

~~~sh
python3 produce.py preview --cells templates/two_char_short/layout.json --score templates/two_char_short/score.tsv
python3 produce.py preview --cells templates/explainer_short/layout.json --score templates/explainer_short/score.tsv
python3 produce.py preview --caption-style science_card
~~~

- layout.json の camera でパン、ズーム、回転の始点・終点、速度変化、動く区間を指定できます。セルの depth と背景の bg_depth で視差を付け、ロゴは fixed、背景は bg_fixed で画面に固定できます。
- 海の演出と --cells の両方で --caption-style に default（従来通り）、manga_pop、science_card、editorial_band、impact_center を指定できます。ショットごとの caption_style が優先されます。
- 背景、セルの変形、星、フォント、字幕をプロセス内で再利用します。画像素材のキャッシュは Python から cells.clear_cache() で消せます。[設定例と調整方法](docs/production.md#phase-2-のカメラと字幕)を参照してください。

## 第5.1稿を再現する

日本語版Windows、Python 3.11以降を想定。リポジトリ直下でPowerShellを使います。まず次のコマンドで台本の検査と全36発話のプレビューができます。

~~~powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py score.py
& $py produce.py preview
~~~

出力は build/v51/preview.jpg。音声や外部サービスは不要です。動画にはFFmpegと日本語音声 Microsoft Sayaka を使います。必要なフォントとFFmpegの要件は下記も参照してください。

~~~powershell
powershell.exe -NoProfile -File scripts/voice.ps1 v51
& $py mix51.py
& $py produce.py clip
& $py produce.py render
~~~

- **build/v51/snow51.mp4** が本編。1080×1920、30fps、映像2,128フレーム、音声込み約71秒。clip.mp4 は先頭532フレームの確認用です。
- subtitles.srt は全文字幕、voice.wav は声のみ、mix.wav は音楽と効果音を含みます。画面には編集表の短い強調字幕を焼き込みます。
- 既定の並列数は1。メモリに余裕があれば render --jobs 4 で4区間を同時に処理できます。FFmpegは concat、setts、loudnorm、libx264、AAC が使えるビルドを用意します。
- 同名の生成物は再出力で更新されます。新しい題材は別の作業コピーで作り、残す動画は build の外へ退避してください。番号付きの音声が残る場合は音声生成が停止します。
- [別題材のモード](docs/production.md#別題材の画像を動かす) では、背景と透過セルをJSONで指定できます。原稿と素材の制作は手動です。外部AIスキルやAPIキーは不要です。

## Linux・共用PCで試す

NumPy と Pillow が使える Python 3.11 以降を用意し、動画用に FFmpeg を PATH に通します。構築済みの venv を使う場合は `python3` を `.venv/bin/python` に読み替えてください。

~~~bash
python3 score.py
python3 produce.py preview
python3 produce.py render --fps 60 --seconds 3 --bgm-only
~~~

最後の例は `build/v51/snow51-bgm-sample.mp4` を作ります。声を使わない場合は BGM と打音の `--bgm-only`、外部音声の `--audio narration.wav`、音声トラックを省く `--silent` から一つ選べます。

- produce.py と render.py の `--fps` は既定30で、小数も指定できます。Linux では Noto Sans / Serif CJK JP を優先します。macOS ではヒラギノ角ゴシックとヒラギノ明朝を探します。日本語フォントの指定は `--font FILE`、環境変数 `CEL_FONT_PATH`（ファイル）、`CEL_FONT_DIR`（従来名のフォルダ）、OS標準の順です。
- 任意の尺・発話数には `python3 produce.py preview --score story.tsv --cells layout.json` を使います。1発話につき1ショットを用意します。[別題材の手順](docs/production.md#別題材の画像を動かす)も参照してください。

## 作例『深海に降る、白い雪。』

| 版 | 尺 | 見比べるポイント |
|---|---:|---|
| [第1稿](docs/v1.jpg) | 15秒 | 魚群とクラゲ、浮遊物、拡大図で一粒の正体を説明 |
| [第2稿](docs/v2.jpg) | 15秒 | 同じ音声に、探査艇、捕食、回転ソナー、タコ探しを重ねる |
| [第3稿](docs/v3.jpg) | 約71秒 | 18カット。3Dの模式図と動く字幕を加え、二粒の行き先を追う |
| [第4稿](docs/v4.jpg) | 約71秒 | 第3稿と同じ語りに観察窓、旅程、捕食と着底の反応を追加 |
| 第5稿 → [第5.1稿](docs/v51.jpg) | 約71秒 | 583文字・36発話。絵と声のタイミングを固定して読みを修正 |

各リンクは絵コンテ形式のプレビューです。リポジトリには描画コード、AI生成の美術素材、読み上げ台本が入っています。音声と完成動画は手元で作れます。

- [制作手順と演出の判断](docs/method.md) — ウェビナーから縦型ショートへの展開、レイヤー分解、視線、字幕、3D
- [次の一本を設計するテンプレート](docs/storyboard.md) — カットごとの秒数、主役と脇の芝居、検証項目

## 第1〜4稿を再現する

日本語版WindowsのPowerShellで、リポジトリ直下から実行します。Python 3.11以降を想定。プレビューに音声、APIキー、FFmpegは不要です。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe render.py v3 preview
~~~

生成先は [build](#出力先) 内の **v3.jpg** です。まずはプレビューで文字の重なりや構図を確認してください。

描画には Windows の Meiryo Bold、游明朝 Demibold、游ゴシック Bold、BIZ UDゴシック Bold、Arial Bold を使います。フォントファイルは同梱していません。フォントの場所は環境変数 CEL_FONT_DIR で指定できます。必要なファイル名は fonts.py の ROLES を参照してください。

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

第4稿は第3稿と同じ音声を使います。上記の mix の後に次を実行します。

~~~powershell
.\.venv\Scripts\python.exe render.py v4 preview
.\.venv\Scripts\python.exe render.py v4 render
~~~

### 第1稿と第2稿を同じ条件で比べる

~~~powershell
powershell.exe -NoProfile -File scripts/voice.ps1 short
.\.venv\Scripts\python.exe render.py v1 mix
.\.venv\Scripts\python.exe render.py v1 render
.\.venv\Scripts\python.exe render.py v2 render
~~~

### 出力先

- build/v1.mp4、v2.mp4、v3.mp4、v4.mp4 は縦1080×1920、30fps。短尺テストには -clip、無音版には -silent が付きます。
- build/short は第1稿と第2稿共通の音声、build/long は第3稿の音声、cuts.npy、subtitles.srt を保存します。
- build/ はGit管理外です。mix と render は同名出力を更新します。残す版は実行前に別名で保存してください。

### 声や台本を替える

音声生成スクリプトは番号付きWAVが残っている場合に停止します。録り直す前に既存ファイルを退避してください。自前音声を使う場合は voice.ps1 を省略し、22,050Hz、16bit PCM、モノラルのWAVを0.wavから順に置いて mix から実行します。現在の作例では仮音声用に読み上げ速度と音高を調整しています。別の声を使うときは mix.py の再生レートも確認してください。

短編は4行・15秒固定、第3〜4稿は18行・音声連動です。長編の各カット内にも秒単位の演出があるため、尺を大きく変えたら再確認してください。画面の強調字幕は scenes.py の words、読み上げは assets/long.txt で別々に編集します。

## 公開範囲と出典

このリポジトリはマリンスノーの第1〜4稿と第5.1稿を動かす作例です。講師キャラクターの制作は技法のみ記録しました。個人のAPIキー、社内素材、有料の音声データは含みません。公開・配布前に利用する画像、フォント、音声の条件を確認してください。

科学解説の参考資料は [NOAA Ocean Service — What is marine snow?](https://oceanservice.noaa.gov/facts/marinesnow.html) です。画面内の生物、粒の大きさや動き、回転図は説明のための演出です。計測器風の表示は実測値を表しません。

</details>
