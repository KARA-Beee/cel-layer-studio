# two_char_short

赤と青のロボットの掛け合い。2、3カット目で話者に寄り、最後だけ manga_pop から impact_center に切り替えます。red.png と blue.png を差し替えて使えます。

4発話、合計8秒。背景、白い輪、主役の depth は順に 0.2、0.36、1 です。左上の badge.png は fixed で画面に固定しています。素材はすべて Pillow で描いたオリジナルです。

リポジトリ直下から実行すると build/v51/preview.jpg に一覧ができます。

```sh
python3 produce.py preview --cells templates/two_char_short/layout.json --score templates/two_char_short/score.tsv
```

無音動画には preview を render --silent に変更します。全カットを同じ字幕にするには各ショットの caption_style を削除して --caption-style で指定します。
