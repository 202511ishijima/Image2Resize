# Image2Resize

Windows 向けの画像処理 GUI アプリです。  
`PySide6` で UI、`Pillow` で画像処理を行います。

## 主な機能

- 対応形式: `jpg / jpeg / png`
- 単体処理 / 一括処理（再帰）
- リサイズ（アスペクト比維持）
  - なし（リサイズしない）
  - 倍率指定
  - 幅指定
  - 高さ指定
  - 長辺指定
- 切り抜き（単体処理のみ）
  - 枠をドラッグ移動
  - ホイールで拡大縮小
  - 枠外を半透明青オーバーレイ表示
- メタデータ削除（ON/OFF）
- JPG 品質指定（初期値 95）
- 上書き保存（ON/OFF）
- 同名ファイル時の連番保存（`_1`, `_2`, ...）

## 動作環境

- Windows
- Python 3.10 以上推奨

## セットアップ

```powershell
cd image2resize
pip install -r requirements.txt
```

## 起動方法

```powershell
python main.py
```

## 使い方（概要）

1. 処理モードを選択（単体 / 一括）
2. 入力画像または入力フォルダを選択
3. 保存先フォルダを選択（上書き ON の場合は自動設定）
4. リサイズ / 切り抜き / 品質などを設定
5. `処理を実行`

## 一括処理の仕様

- 指定フォルダ配下を再帰的に処理します
- 切り抜きは一括処理では無効です
- 壊れた画像や処理失敗画像はスキップし、ログに表示します

## 設定の自動保存

- 設定は自動保存され、次回起動時に復元されます
- 保存先: `C:\Users\<ユーザー名>\.image2resize\settings.json`
- 単体画像パスは保存対象外です

## exe 化（PyInstaller）

```powershell
pip install pyinstaller
pyinstaller --noconfirm --clean --onefile --windowed --name Image2Resize --collect-all PySide6 main.py
```

生成物:

- `dist\Image2Resize.exe`（配布対象）
- `build\`（中間ファイル。削除して OK）
- `Image2Resize.spec`（ビルド設定）

## 配布時のメモ

- `Image2Resize.exe` 単体で配布可能（Windows 向け）
- 配布先 PC に Python は不要です
- 初回起動時にセキュリティソフトで確認が出る場合があります

## プロジェクト構成

```text
image2resize/
  main.py
  requirements.txt
  app/
    core/
      image_processor.py
      batch_processor.py
    models/
      settings.py
    ui/
      main_window.py
    widgets/
      image_preview.py
    utils/
      file_utils.py
      app_settings.py
```
