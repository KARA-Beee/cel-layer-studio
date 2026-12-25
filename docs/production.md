# 第5.1稿を別の題材で作る

目標は、最初の問いを覚えているうちに手掛かりが増え、最後に映像で答えが分かる一本。まず冒頭4発話を作ってスマホで聴き、続きが気になるかを確認する。制作環境は [README](../README.md) を参照。

## 1　題材を一問に絞る

問い、答え、目で追う主役、途中で意外に思う事実、最後に戻る絵を一行ずつ書く。数字や断定には出典と適用範囲を記録する。創作の例と実測値を区別し、図の縮尺が違う場合は「模式図」と画面に書く。

例えば「同じ二点を結ぶ直線とジグザグ、どちらが長い？」なら、同じ幅に収まる二本の道を用意する。長さを比べるときは折れ線の各辺を伸縮させず、端から回転・移動して一直線につなぐ。色だけに頼らずＡとＢの印を最後まで残す。

| 発話 | 語りの例 | 画面と音のきっかけ | 強調字幕の上段／下段 |
|---|---|---|---|
| 1 | 同じ場所から出発して、同じ場所に着く二本の道。 | 始点と終点を順に点灯し、二本の線を描く | 同じ２点／２つの道 |
| 2 | まっすぐとジグザグ。歩く距離も同じかな？ | 二本を同じ倍率で寄せ、Ｂの角だけ光らせる | 同じ幅なら／同じ長さ？ |
| 3 | じゃあ、角をひとつ伸ばしてみよう。 | 辺を回転。動かす前の輪郭を薄く残す | 角をひとつ／開いてみる |
| 4 | あれっ、もうゴールを飛び出した！ | はみ出た先端に寄り、短い打音。次は角を増やす | 終点を／超えた！ |

同じ速度で二つの点を走らせる、辺の長さを足す、角度を浅くして差が縮む様子を見せる、の順に展開できる。辺の回転中心はセル中心なので、端を固定する場合は中心座標も動かす。厳密な円弧運動は cells.py に支点の計算を加える。

## 2　18場面を36発話に割る

[編集表](../assets/score.tsv) を別の作業コピーで開く。UTF-8のタブ区切りを維持する。1行が一発話、連続する2行が一場面。奇数行で見せ、偶数行で寄る、変わる、答える。まず既存の時間枠を借りる。

| 発話番号 | 役割 | マリンスノーでの例 | 他の題材で決めること |
|---|---|---|---|
| 1〜4 | 問い、予想外の答え、次の疑問 | 魚は食べる。ではこの粒は届く？ | 冒頭で答えを一つ渡す |
| 5〜10 | 名前と起源 | 氷ではない。海面から沈む | 固有名詞より先に現象を見せる |
| 11〜16 | 材料、拡大、変化 | フン、砂、回転図、合体 | 仕組みを動作で示す |
| 17〜22 | 物差しを変える | 数センチ、何週間 | 同じ単位で並べる。比較の基準を描く |
| 23〜30 | 分岐と回収 | Ａを捕食、Ｂは着底 | どちらがどうなったかを画面に残す |
| 31〜36 | その先と結末 | 食べ方、分解、命をつなぐ雪 | 問いに答え、最初の絵を別の意味で見せる |

- start と end は30fpsの開始フレームと終了境界。end のフレームは次の発話。先頭0、末尾は作例で2128。隣同士で境界を共有し、各行24フレーム以上にする。例えば173〜224は51フレーム、1.7秒。
- text は全文字幕。reading は音声専用。「誰かのお腹？」を「だれかのおなか？」にする。数詞、固有名詞、助数詞、「先生方」なども声で確認する。
- lead と hit は画面の上下二段。上で予告し、下に動詞や数値を置く。目安は各8文字以内。全文を追いたい人にはSRTを渡す。
- 別題材では1発話以上で任意の尺にできる。奇数なら最後の1発話だけで1場面。海の専用演出は36発話用。

## 3　声で編集点を決める

READMEの環境を用意し、リポジトリ直下で実行する。

~~~powershell
$py = ".\.venv\Scripts\python.exe"
& $py score.py
powershell.exe -NoProfile -File scripts/voice.ps1 v51
& $py mix51.py
~~~

score.py は文字数と毎分の文字数を出し、秒間11文字超や長い強調語を Review として表示する。数字や漢字は実際の音の長さと合わないので、まず build/v51/voice.wav を等速で聴く。mix51.py の Check speech tempo は時間枠に対する元音声の長さの警告。早口で語尾が潰れたら冗長な前置きを削り、隣の行から数フレームを譲る。全体の一律加速は最後に検討する。

自前音声なら voice.ps1 を省略し、22,050Hz・16bit PCM・モノラルの 0.wav〜35.wav を build/v51 に置く。原音は別に保存する。ミキサーは元音声の長い空白を詰め、発話枠に収める。意図した間が消えるときは mix51.py の read と pauses を調整する。伴奏は136 BPM。発話番号2、11、16、25、30に打音がある。新しい台本では mix51.py と dense.py の強調番号（コードでは0始まり）を合わせる。

一行だけの修正は、その行の reading を直し、既存の build/v51 を別名に退避して音声を再作成。時刻は保ったまま mix、preview、render を再実行する。text だけを直したときもSRTの再作成には mix が必要。

## 別題材の画像を動かす

[assets/layout.json](../assets/layout.json) は動作確認用の36行分の配列。同じ仮素材を繰り返すので、各行を絵コンテに合わせて差し替える。題材ごとに assets 内にフォルダを作り、JSONと画像をまとめる。ファイル名はJSONの場所からの相対パス。マリンスノーの素材を使わずに試す場合は、[ウェビナー実習](webinar.md) のテンプレートと専用の編集表を使う。

1. 縦9対16の背景、主役、手前を横切る物、比較用の印を別々に作る。背景は被写体の裏も描き、動くセルは余白を詰めた透過PNGにする。
2. 配列の1要素を次のように記述する。例では最初にＡを出し、発話の35％からＢを出す。別途 board.png、a.png、b.png を用意する。

~~~json
{
  "bg": "board.png",
  "top": false,
  "layers": [
    {"file":"a.png","from":[260,610,220,-8,0],"to":[490,610,660,0,1]},
    {"file":"b.png","span":[0.35,1],"from":[280,920,240,6,0],"to":[490,920,660,0,1]}
  ]
}
~~~

3. 背景は中央で1080×1920に切り抜く。layers は奥から手前。from と to は中心X、中心Y、幅px、反時計回りの角度、不透明度（0で透明、1で不透明）。span は発話内の開始・終了割合で範囲外では消える。次の発話に動きをつなぐときは前の to を次の from に写す。
4. top が false なら字幕は下、true なら上。主役の位置と重なる場合は切り替える。二発話目は寄りや別角度を明示して変化をつける。静止物は from と to を同じにする。
5. 下の全コマンドに --cells を付ける。省略時は海の専用演出に戻る。新しい題材の映像には汎用セル、強調字幕、音声、打音が入る。魚群、追跡窓、回転図などは海の専用演出。新しい図解は別セルで用意するか、cells.py の字幕直前に描く。

~~~powershell
& $py produce.py preview --cells assets/layout.json
& $py produce.py clip --cells assets/layout.json
& $py produce.py render --cells assets/layout.json --jobs 2
~~~

### Linux・共用PCで別の台本を使う

NumPy、Pillow、FFmpeg を用意する。構築済みの venv では python3 の代わりに `.venv/bin/python` を使う。Noto Sans / Serif CJK JP を自動で探す。日本語の全書体を指定する場合は `--font FILE` または環境変数 `CEL_FONT_PATH` を使う。コマンドの指定が優先される。

~~~bash
python3 score.py story.tsv --fps 60
python3 produce.py preview --score story.tsv --cells layout.json
python3 produce.py render --score story.tsv --cells layout.json --fps 60 --bgm-only
~~~

- JSON の要素数は台本の発話数と合わせる。プレビューは最大6列。動画は約18秒ごとに分割して連結する。clip は先頭1/4（端数切り上げ）。`--seconds 3` で冒頭3秒までに制限できる。
- `--fps` は出力用で既定30。60や29.97でも編集表は30fps基準のまま。音声の尺も変わらない。
- `--bgm-only` は bgm.wav を生成する。代わりに `--audio narration.wav` で外部音声を映像尺に切り詰めるか無音で補い、`--silent` で音声を省ける。3つは併用不可。snow51 / clip に順に -bgm、-audio、-silent が付き、秒数指定時はさらに -sample が付く。台本やfpsだけを変えると同名の出力を更新する。
- 番号付き音声は0から発話数分を用意し、`python3 mix51.py --score story.tsv` で mix.wav を作る。voice.ps1 v51 は従来どおり assets/score.tsv を読む。伴奏だけを先に聴くには mix51.py に `--bgm-only` を付ける。

## 5　完成判定

- まず preview.jpg を左上から読む。36枚中、同じ画面に見える隣接カットでは位置、倍率、登場物のいずれかを変える。
- clip.mp4 を等速で見て、最初の問い、答え、次の疑問を声だけで言い直せるか確認。無音でも主役の行方が追えるか試す。
- 本編はスマホの実際の表示で、ボタンや説明欄に主語と結論が被らないか確認する。早口の印象と内容の理解を別々に記録する。
- 二度目に初めて気づく脇役を一つ置く。主役の決定的な瞬間を隠したら、脇役の開始をずらす。
- 映像、音声、出典、素材と音声の利用条件を確認する。前版と比較するときは同じ区間を順番に再生し、変えた条件を記録する。

~~~powershell
ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames,duration -of csv build/v51/snow51.mp4
ffmpeg -v error -xerror -i build/v51/snow51.mp4 -f null -
~~~

映像は2,128フレーム、70.933秒。音声込みの作例は71秒。エラーが出たら該当区間を確認する。使用するランタイム、フォントや音声のバージョンで結果は変わり得る。

## Phase 2 のカメラと字幕

[ロボットの掛け合い](../templates/two_char_short/) と [多角形の解説](../templates/explainer_short/) は各4発話、合計8秒。フォルダごと複製し、score.tsv の台詞と layers 内の画像を差し替える。次の例はリポジトリ直下で実行する。

~~~sh
python3 score.py templates/explainer_short/score.tsv
python3 produce.py preview --cells templates/explainer_short/layout.json --score templates/explainer_short/score.tsv
python3 produce.py render --cells templates/two_char_short/layout.json --score templates/two_char_short/score.tsv --fps 60 --silent
~~~

### ショットの書き方

次は two_char_short の素材を使った1発話分。layout.json の配列の中に置く。

~~~json
{
  "bg": "layers/back.png",
  "bg_depth": 0.25,
  "camera": {
    "from": [540, 960, 1.08],
    "to": {"x": 460, "y": 850, "zoom": 1.4, "angle": 3},
    "ease": "ease_in_out",
    "span": [0.1, 0.85]
  },
  "layers": [
    {"file": "layers/red.png", "depth": 1,
     "from": [440, 800, 365, -4, 1], "to": [460, 790, 365, 4, 1]},
    {"file": "layers/badge.png", "fixed": true,
     "from": [205, 208, 212, 0, 1], "to": [205, 208, 212, 0, 1]}
  ],
  "caption_style": "manga_pop"
}
~~~

- カメラの x、y は画面中央に映す原画上の点。配列は [x, y, zoom, angle] の先頭2〜4個、オブジェクトは任意の項目を指定できる。省略値は順に 540、960、1、0。角度は度単位で反時計回りが正。数値は有限、倍率は 0.1〜8。静止画角には `"camera": {"zoom": 1.2}` または from だけを使う。camera を省略するか null にすると従来の配置になる。
- span は発話の長さを1とした開始・終了位置で、0 ≤ 開始 < 終了 ≤ 1。既定は [0, 1]。例では最初の10%と最後の15%はカメラが止まる。ease は両端で緩やかな ease_in_out が既定。一定速の linear、加速する ease_in、減速する ease_out も選べる。
- depth はカメラの移動量、等倍からの倍率差、回転角に掛ける係数。既定の1で主役を置き、遠景を0.3にすると奥行きが出る。fixed を true にすると画面上でセル自身の動きだけが残る。背景の bg_depth も既定は1。bg_fixed が true なら0と同じ。実効倍率の下限は0.05で、変換後のセル幅は1〜4320ピクセル。背景は1080×1920に合わせてから変換する。パンや回転で黒い縁が見えたら、倍率を上げるか背景を固定する。

### 字幕とキャッシュ

海の専用演出と --cells のどちらでも `--caption-style` を指定できる。ショットの caption_style が優先されるため、テンプレート全体を一括変更するときは各ショットの指定を外す。top を true にすると字幕が上に移る。

| スタイル | 見せ方 |
|---|---|
| default | 従来の出現タイミングと星の演出 |
| manga_pop | 縁取り、影、跳ねる強調語と斜線 |
| science_card | 半透明の紺色カードに見出しと答え |
| editorial_band | 左の細い縦線と明朝体の強調語が帯とともに登場 |
| impact_center | 中央の暗い帯に大きな決め台詞。top で中央より上に移動 |

追加の4種類はフォントの描画範囲を測って横幅に合わせる。長文ほど小さくなるため、強調語は8文字以内を目安にする。

各ワーカーは読み込み画像64件、背景32件、リサイズと回転・透明度処理を各24件、オーバーレイの透過 PNG を8件まで再利用する。星、フォント探索、フォント、字幕の文字画像も再利用する。高解像度の素材や並列数が多いとメモリ消費が増える。Python 内で素材を同じパスに上書きしたときや初回処理の計測前は `cells.clear_cache()` で背景とセルの画像キャッシュを消す。CLI の再実行時は自動で新しいプロセスになる。

## Phase 3 のアニメーション字幕

[作例](../templates/overlay_short/) は、台本の lead と hit を使って各発話の字幕を作る。時刻は台本の30 fpsを基準とし、60 fps 出力なら2秒で120枚の 1080×1920 透過 PNG になる。

### 準備

Linux では Chrome または Chromium と Noto Sans CJK JP を用意する。Windows では標準のインストール先にある Edge と Chrome を自動検出する。macOS では /Applications と ~/Applications にある Google Chrome、Chromium、Microsoft Edge を自動検出する。別の場所にある場合は、Linux のシェルで `export CEL_BROWSER_PATH="$(command -v chromium)"`、PowerShell で `$env:CEL_BROWSER_PATH = (Get-Command msedge.exe).Source` のように指定する。PATH にない場合は実行ファイルのフルパスを設定する。Windows では以下の python3 を python に読み替えてもよい。

~~~sh
python3 verify_vendor.py
python3 overlays.py render --preset anime_kinetic --lead "三角形の辺は" --hit "三本" --fps 60 --seconds 2 --out build/test-text --top
python3 overlays.py batch --layout templates/overlay_short/layout.json --score templates/overlay_short/score.tsv --fps 60 --out build/overlays
python3 produce.py render --silent --cells templates/overlay_short/layout.json --score templates/overlay_short/score.tsv --fps 60 --overlay-dir build/overlays
~~~

batch は対象の発話ごとに `shot_00/frame_000000.png` からの連番と、出力先直下の `overlays_manifest.json` を作る。専用の出力先を使う。再生成時には同名の連番を上書きし、余った末尾のフレームを消す。台本、字幕設定、フォント、fps を変えたら再生成する。

一括生成する場合は最後のコマンドに `--overlay-render` を追加する。分割処理の前に一度だけ生成する。`--overlay-dir` を省くと保存先は `build/v51/overlays` になる。両方の指定を省くと preset のある発話にも従来の字幕が付く。

### layout.json の指定

各ショットに次のような項目を追加する。

~~~json
"overlay": {
  "preset": "rough_highlight",
  "annotation_type": "circle",
  "accent": "#FF7858",
  "top": true,
  "span": [0.1, 0.9],
  "opacity": 0.95,
  "suppress_caption": true
}
~~~

- `anime_kinetic` は lead を丸いバッジに入れ、hit を一文字ずつ表示する。
- `rough_highlight` は highlight、underline、circle、box から選べる。単体生成では `--annotation-type underline --accent "#FFD54F"` のように指定する。
- `torph_morph` は lead から hit に変形する。開始位置は字幕区間に対する割合 `morph_at`（既定 0.35）。`from_text` と `to_text` で両端の文言を変更できる。
- `top` の既定値はショット側の設定。ブラウザー用の `font_family` は CSS のフォント名で指定する。既定の優先順は Noto Sans CJK JP、Meiryo、Yu Gothic、sans-serif。Pillow 用の --font とは別に設定する。
- `span` は発話の長さに対する開始と終了の割合（開始を含み終了を含まない）。既定は全区間。透明度は 0～1。既定の前面配置では発話の全区間で Pillow 字幕を省く。両方を重ねる場合は `suppress_caption` を false にする。
- 手持ちの連番は `"overlay": {"sequence": "layers/text"}` と書く。layout.json のあるディレクトリ内に置き、ファイル名はゼロ埋めして名前順に並べる。この指定は追加のオプションなしで有効になる。

### 通信と検証

`python3 overlays.py verify` と `python3 verify_vendor.py` は同じ検査を行う。生成前にも [同梱ファイル](../vendor/text-animation/) の SHA256SUMS と実ファイルを照合し、欠落、改変、余分なファイル、シンボリックリンクがあれば停止する。チェックサム一覧自体は信頼できる版を使う。

HTTP と Chrome DevTools は 127.0.0.1 の一時ポートを使う。ブラウザーは一時プロファイルで起動する。HTML はエスケープした JSON を読み、字幕をテキストとして挿入する。CSP でスクリプトを同一オリジンに制限し、CDP でページのリクエストをローカル配信元、file://、data:、about:blank に限定する。外部 CDN や npm は不要。ループバック通信を禁止する環境では別の環境で生成した PNG を利用する。

Linux では通常のブラウザーサンドボックスを有効にしておく。隔離済みの実行環境でサンドボックスが起動できない場合のみ、保護が弱くなることを確認したうえで `CEL_BROWSER_NO_SANDBOX=1` を指定できる。再現性を保つにはブラウザーとフォントの版も揃える。

## Phase 4 の強調字幕と動く図解

Phase 3 と同じ環境で、ショットに次のような配列を加える。例では温度計をセルの間に置き、字幕を画面下に固定する。上の手順の `--overlay-render` で生成する。

~~~json
{
  "bg": "layers/back.png",
  "layers": [],
  "overlays": [
    {
      "preset": "thermometer_gauge", "lead": "温度比較", "hit": "",
      "hot_label": "表面", "hot_value": "72℃", "hot_level": 0.85,
      "cold_label": "中", "cold_value": "4℃", "cold_level": 0.18,
      "z_order": "mid", "depth": 0.6, "x": 20, "y": -510,
      "scale": 0.9, "rotation": 0
    },
    {
      "preset": "rich_subtitle", "theme": "cool_serif", "lead": "",
      "hit": "中は[[cool:冷たい]]", "z_order": "front", "fixed": true
    }
  ]
}
~~~

### 文字と小道具

台本の lead と hit は各項目で上書きできる。不要な行は空文字列にする。`[[accent:注目]]` は accent の指定色、`[[em:重要]]` は下線付きの強調、`[[cool:低温]]` は寒色、`[[warm:高温]]` は暖色。入れ子は使わない。未知の名前、空の強調、閉じ忘れ、HTML は文字として扱う。長い行は自動縮小されるので、スマホで読める長さを確認する。

| preset | 指定と動き |
|---|---|
| rich_subtitle | 白縁の文字が浮き上がる。theme は warm_serif（既定）、cool_serif、gothic_glow。top で上段へ移動 |
| prop_tag | 上から落ちて揺れる吊り札。lead を小さな見出しに使う |
| prop_note | variant は斜めの card（既定）、画鋲付きの pin、右上の半透明な annotation |
| prop_badge | 真鍮枠の見出し。prefix に「Q.」などを指定すると lead に優先 |
| comic_burst | ギザギザの吹き出しが弾んで登場。短い hit が向く |
| odometer_counter | start_value（既定 0）から end_value（既定 100）まで整数を回転表示。digits で最低桁数、unit で単位、label または lead で見出しを指定 |
| thermometer_gauge | hot_label、hot_value、hot_level の既定は「表面」「72℃」と 0.85。cold_label、cold_value、cold_level のいずれかで比較用の2本目を追加。既定は「中」「4℃」と 0.18。液面は 0〜1 で表示文字と別に指定 |
| cpu_formula | lead が見出し。lines に式の文字列配列を渡す。省略時は hit を改行で分割。result は強調する最終行。進捗バーと順に表示 |

### 重なりとカメラ

- 単体の `overlay` オブジェクトは従来どおり `shot_00` に出力する。`overlays` または `overlay` に配列を指定すると、1件でも `shot_00_00` から始まる。手持ちの sequence は配列の番号を保って生成を飛ばす。生成した全項目を overlays_manifest.json の shots に記録する。
- z_order は back が背景直後、mid がセル数の半分（切り捨て）を描いた後、front（既定）が字幕を含む最前面。整数は描画済みのセル数で、0〜セル総数に収める。同じ位置では配列の後の項目が手前になる。
- suppress_caption はショット全体に適用する。明示値があればそれを優先し、複数の指定が競合すると true を優先する。省略時は front が1つでもあれば通常字幕を省き、それ以外は残す。
- x、y は透過 PNG 全体の中心からの移動量（px、右と下が正、既定 0）。scale は正の倍率（既定 1）、rotation は反時計回りの角度（度、既定 0）。画面中心を基準に変形する。depth 省略時と 0 は画面固定。1 で通常のセルと同じカメラ移動、0.5 で半分の視差になる。fixed が true なら depth にかかわらずカメラの影響を受けない。
