# outlog

zsh で普段どおり実行したコマンドの出力を一時保存し、あとからファイルに取り出します。コマンドの再実行はしません。Python 3 と zsh が必要です（Linux/macOS の対話端末用）。

## インストール

```sh
git clone https://github.com/kumama-nui/outlog.git
cd outlog
mkdir -p "$HOME/.local/bin"
install -m 755 outlog "$HOME/.local/bin/outlog"
export PATH="$HOME/.local/bin:$PATH"
```

`~/.local/bin` が PATH に含まれていない場合は、最後の `export` 行を `.zshrc` にも追加してください。

## 使い方

```sh
outlog start                 # 記録付きの zsh を開く
# ここから通常どおりコマンドを実行
outlog save 結果.txt          # 直前のコマンドの出力を保存
outlog list                  # 記録したコマンド番号・終了コードを確認
outlog save --id 3 過去.txt   # 指定したコマンドの出力を保存
outlog show --id 3           # ファイルを作らず表示
outlog save --all 全体.txt    # 入力・プロンプトも含むセッション全体
exit                        # 記録付き zsh を終了
```

`outlog list` / `save` / `show` 自体は直前の記録を置き換えません。パイプやリダイレクトを含む一行は、一つのコマンドとして記録します。標準出力と標準エラーは端末に表示された順番で一緒に保存します。

毎回開始する手間を省くには、一度 `outlog install` を実行します。既存の `.zshrc` のバックアップを作成して自動開始設定を追加し、次に開く対話端末から有効になります。解除するには `.zshrc` の `# >>> outlog automatic recording >>>` から `# <<< outlog automatic recording <<<` までを削除します。

終了後も一時ファイルが残っていれば取り出せます。記録付きシェルの外では最新セッションが既定です。

```sh
outlog list --sessions
outlog list --session session-20261225-120000-12345678
outlog save --session session-20261225-120000-12345678 --id 3 結果.txt
```

既存の出力先は上書きしません。必要な場合だけ `--force` を付けてください。保存時は色などの ANSI 制御コードを除き、端末の CRLF を LF に直します。制御コードも含めて残す場合は `--raw` を指定します。進捗表示の上書きや全画面アプリの表示は、画面の完成形ではなく端末への出力列として残ります。

記録は `${TMPDIR:-/tmp}/outlog-ユーザーID/` に置きます。ディレクトリは本人だけがアクセスできる権限、記録ファイルは本人だけが読み書きできる権限で作成します。容量による切り捨てはせず、OS の一時ファイル削除まで保持します。大きな出力はディスクを消費するため、不要になった終了済みのセッションディレクトリは削除してください。必要な記録は通常のファイルへ保存しておいてください。

記録開始前の出力は取り戻せません。ファイルへのリダイレクトなど、端末に届かない出力も対象外です。バックグラウンド処理の出力は、その時実行中のコマンドに混ざる場合があります。コマンド間の出力も `--all` には残ります。画面に表示された機密情報とコマンド文字列も記録されます。端末のエコーが無効なパスワード入力は記録しません。

## 開発

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q tests/test_outlog.py
```

テストでは実際の対話 zsh を起動し、長い出力、標準エラー、Ctrl+C、終了後の保存などを確認します。実行時に追加の Python パッケージは不要です。動作確認済みの環境は Linux / Python 3.14 / zsh です。macOS での動作は未検証です。
