# explainer_short

三角形から六角形まで辺を数えます。3.png〜6.png が図版です。science_card と editorial_band を交互に使い、図の回転に合わせてカメラを寄せます。

4発話、合計8秒。背景、白い輪、主役の depth は順に 0.2、0.36、1 です。左上の badge.png は fixed で画面に固定しています。素材はすべて Pillow で描いたオリジナルです。

リポジトリ直下から実行すると build/v51/preview.jpg に一覧ができます。

```sh
python3 produce.py preview --cells templates/explainer_short/layout.json --score templates/explainer_short/score.tsv
```

無音動画には preview を render --silent に変更します。全カットを同じ字幕にするには各ショットの caption_style を削除して --caption-style で指定します。
