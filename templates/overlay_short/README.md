# 図形の辺を数える6秒

リポジトリ直下で実行します。図形と背景は explainer_short の素材を再利用しています。

~~~sh
python3 verify_vendor.py
python3 produce.py render --silent --cells templates/overlay_short/layout.json --score templates/overlay_short/score.tsv --fps 60 --overlay-render
~~~

三角形では「三本」が一文字ずつ弾み、四角形では「四本」に線を引きます。五角形では「辺は何本？」が「辺は五本！」に変わります。各ショットは2秒です。

出力は `build/v51/snow51-silent.mp4`。背景やカメラだけを直すときは、末尾の `--overlay-render` を `--overlay-dir build/v51/overlays` にすると字幕を再利用できます。どちらも省くと Pillow 字幕で確認できます。[ブラウザーの準備と設定](../../docs/production.md#phase-3-のアニメーション字幕)も参照してください。
