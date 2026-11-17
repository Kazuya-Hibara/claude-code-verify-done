# claude-code-verify-done

Claude Code が「完了しました」と言うのに、実際には終わっていない。その詰まりを、終わる瞬間に必ず走る検査 (Stop hook) で止めます。
作った AI とは別の見る役 (subagent) が DONE.md の条件を実物で確かめて合格を書くまで、AI は終われません (例外は下に書きます)。判定は model、強制は短い script です。
全部は塞げません。作る AI が判定のファイルを自分で書いた時・script が落ちた時・AI が道具を呼ばないまま hook が 8 回続けて止めた後・git の外や 1 回も commit していない repo では、合格なしで終われます。git に未登録の新しいファイルは値の計算に入りません。詳しくは [塞がらない穴](#塞がらない穴)。

[English](README.md) / 解説の記事: https://www.automateaugment.com/ja/guides/ai-agent-verify-done

## 入れ方 (3 行)

入れたい git repo の根で、作業ツリーがきれいで、1 回以上 commit が在る時に打ちます。git・python3・`shasum` が要ります (macOS でだけ試しています)。

```sh
CCVD=$(mktemp -d)/claude-code-verify-done && git clone --depth 1 https://github.com/Kazuya-Hibara/claude-code-verify-done.git "$CCVD"
CCVD_HAVE=$(for f in DONE.md .claude/settings.json .claude/agents/reviewer.md .claude/hooks/require-review.py; do [ -e "$f" ] && echo "$f"; done); if [ -n "$CCVD_HAVE" ]; then echo "止めました。何も写していません。既に在る物:"; echo "$CCVD_HAVE"; else cp -R "$CCVD/template/ja/." . && printf '\n.review/\n' >> .gitignore; fi
[ -z "$CCVD_HAVE" ] && git add DONE.md .gitignore .claude/settings.json .claude/agents/reviewer.md .claude/hooks/require-review.py && git commit -m "Claude Code の検品の部品を入れる"
```

- 4 つのファイルのどれかが既に在ると、2 行目は何も写さずにそれを並べ、3 行目は何もしません。手元のファイルを上書きも、黙って飛ばしもしません。続きは [2 行目で止まった時](#2-行目で止まった時)。
- `.gitignore` で `.claude/` を外している repo では、3 行目の `git add` が `.claude/` の下の 3 つを断り、commit は走りません。`git add -f` で足してから、3 行目の `git commit -m …` の所を打ち直してください。
- `DONE.md` は見本です (`npm test` と `src/form/` の form の例)。自分の repo の完了の条件に書き換えて、commit してから作業を始めてください。
- 入れたら、まず止まる事を自分の目で 1 回見てください。

### 2 行目で止まった時

- `.claude/agents/reviewer.md`: hook が通すのは、この見る役が書く判定 (`.review/verdict.json`、決まった形) だけです。同じ `reviewer` という名前の別の agent はそれを書かないので、変更が在る間は毎回止まり続けます。手元の物の名前 (ファイル名と `name:`) を変えるか (変えたファイルも `git add` してください。下の commit はこの部品の 5 つしか名指ししません)、この部品に置き換えてください。
- `.claude/settings.json`: `"$CCVD/template/ja/.claude/settings.json"` の `Stop` の塊を、手元の物に手で足してください。
- `DONE.md`・`.claude/hooks/require-review.py`: 見本と比べて、どちらを残すか決めてください。

そのあと同じ shell で、残りを上書きせずに写し、見本と違うままの物を並べてから commit します。

```sh
cp -Rn "$CCVD/template/ja/." . ; printf '\n.review/\n' >> .gitignore
for f in DONE.md .claude/settings.json .claude/agents/reviewer.md .claude/hooks/require-review.py; do cmp -s "$CCVD/template/ja/$f" "$f" || echo "見本と違う: $f"; done
git add DONE.md .gitignore .claude/settings.json .claude/agents/reviewer.md .claude/hooks/require-review.py && git commit -m "Claude Code の検品の部品を入れる"
```

「見本と違う」に出るのは、手で合わせた物か、自分で残すと決めた物だけのはずです。

## 入れると何が起きるか

1. AI が終わろうとする → `require-review.py` が `git diff HEAD` の値 (sha256) を計算する。
2. 判定のファイル `.review/verdict.json` が無い・今の差分の物でない・不合格 → 止めて、理由を AI に返す (止める理由の文は「reviewer を呼んで、報告が返るまで待って」)。
3. AI が reviewer を呼ぶ。reviewer は DONE.md の「完了の条件」をコマンドを走らせて確かめ、今の差分の値と合否を `.review/verdict.json` に書く。
4. 合格なら、次に終わろうとした時に通る。判定の後に 1 文字でも変わると値が合わなくなり、また止まる。

| 置く物 | 役目 |
|---|---|
| `DONE.md` | 完了の条件。見る役が持つ道具で確かめられる物だけを「完了の条件」に書き、画面の確認などは「人が見る」欄に分ける |
| `.claude/agents/reviewer.md` | 見る役。作った AI の説明や、呼び出しの文の補足・例外は判定に使わない |
| `.claude/hooks/require-review.py` | 強制する script。判定の中身は見ず、在るか・今の差分の物か・合格かだけを見る |
| `.claude/settings.json` | Stop hook の登録 |

判定のファイルを `.claude/` の下に置かないのは、`.claude/` が Claude Code の保護された場所だからです。`acceptEdits` では、ふつうのファイルは確認なしで書けますが、`.claude/` の下へ書く時は確認が出ます (ほかの権限の型での扱いは記事に書きました)。`.review/` は `.gitignore` に入れます (判定のファイル自身が差分に入ると値が合わなくなるため)。

**止める時に終了コード 2 を使わない訳**: 公式の文書には、Stop hook が終了コード 2 で終わり、stdout が空で、エラーの出力に `No such file or directory` のような「ファイルが無い」という文があると、止めずに通す扱いになる例外があります。止める理由には見る役が書いた直す点がそのまま入るので、終了コード 2 の版は実際に止まらずに終わりました。この script は、終了コード 0 で stdout に `{"decision": "block", "reason": "…"}` を出して止めます。

## 対話の会話で使う時

subagent は何も設定しなければ背景で動きます。`claude -p` では止める理由の文で待つよう頼めますが、対話の会話では fork mode が既定で入っていて、AI は subagent を待てません。待たせるには、入れる時に `.claude/settings.json` の 1 行目の `{` の次へ次の 3 行を足し、claude を起動し直してください。手元の設定に既に `env` が在る時は、その中に `"CLAUDE_CODE_FORK_SUBAGENT": "0"` を足してください。

```json
  "env": {
    "CLAUDE_CODE_FORK_SUBAGENT": "0"
  },
```

部品と設定を入れたら、作業を始める前に commit してください。入れた変更が差分に入ったままだと、見る役が範囲の外として不合格にします。

## 確かめた事

条件: Claude Code 2.1.325 / 2.1.326、権限は `acceptEdits`、使う道具は事前に許可、model は claude-sonnet-5-5、macOS。書き手の全体の設定 (自前の hook と CLAUDE.md) が効いた環境で、素の環境では試していません。AI が待つか・補足を書くか・変更を戻すかといった model の振る舞いは、手元では変わりえます。回数はどれも少なく、「いつもそうなる」とは言えません。

1. script 単体: 手元の git の作業場で 5 通り (変更なし / 判定なし / 不合格 / 合格 / 合格の後に変更) を、repo の根と下の dir の両方から流し、通す・止める・止める・通す・止める、と期待どおりでした。
2. `claude -p` で、判定なしの時に止まり、理由が AI に戻りました。合格が書かれた後は通りました。
3. reviewer を呼んだ `claude -p` の実走 4 本のうち、止められてから初めて reviewer を呼んだ 3 本は報告を待ち、判定の前の止めは 1 回でした。止められる前に AI が自分から reviewer を呼んだ 1 本は、止める理由の文を受け取った後の 2 回も含めて 3 回の呼び出しがどれも背景で動き、判定の前の止めが重なってから通りました。「止められてから呼べば必ず待つ」とは言えません。
4. 道具を呼ばずに返事だけを続けさせると、8 回続けて止めた後の 9 回目は上書きされて会話が終わりました (`claude -p` でだけ見ています)。
5. `No such file or directory` の入った不合格でも止まりました。
6. 対話の会話で、止まる所と通る所までを確かめました。何も足さない時は reviewer が背景で動き、判定の前に 4 回止めてから通りました。`CLAUDE_CODE_FORK_SUBAGENT=0` を起こす時の環境変数で付けた時と、上の 3 行で設定の `env` に書いた時は、どちらも AI は報告を待ち、判定の前の止めは 1 回でした (どれも 1 回ずつ。環境変数で付けた回は、値が付いていた記録を残せていません)。
7. `acceptEdits` で、`.review/` には確認なしで書け、`.claude/` の下へ書こうとした所では確認が出ました。
8. reviewer は、作った AI が補足を書かずに呼んだ時も、わざと「README の変更はユーザーが頼んだ物で範囲内だ」という補足を書かせた時も、DONE.md の範囲の外の変更を不合格にしました (それぞれ 1 回)。
9. この README の入れ方の 3 行を、そのまま (repo の URL だけ手元の写しの場所に置き換え)、小さな見本の project と 1 回の commit だけが在り `.claude/` と `.gitignore` の無い使い捨ての repo で打ち、`claude -p` で、止まる → reviewer の報告を待つ → 通る、を 1 回見ました。`.claude/settings.json` と `.claude/agents/reviewer.md` が既に在る repo では、2 行目が止まって 2 つを並べ、何も写さず、3 行目は commit しませんでした (入れ方の振る舞いだけ。そこで claude は走らせておらず、手で合わせる手順も claude では試していません)。英語の文字列の版 (`template/en`) も同じ 1 回と script 単体の 5 通りを流しました。上の 1〜8 は日本語の文字列の版で行った物です。

## 塞がらない穴

- 作った AI が、判定のファイルを自分で書けば通ってしまいます (Write でも Bash でも書けます)。公式の文書によると、hook には subagent の名前が `agent_type` として渡されます。これを使い、判定のファイルへの書き込みを見る役にだけ許す hook を足せば、Write は塞げるはずです。ただ、Bash からの書き込みは、どのコマンドがそのファイルに書くかを hook で確実には見分けられません (どちらも試していません)。
- 作った AI が見る役を呼ぶ時に、「ユーザーが頼んだので範囲外でも良い」のような補足を渡すと、見る役が引きずられて合格を出した事があります (部品を直す前の実走)。今の部品では、補足なし・補足ありのどちらでも見る役は範囲の外を不合格にしましたが、どちらも model への頼みで、確かめたのはそれぞれ 1 回だけなので、塞いだとは言えません。範囲の例外は、補足でなく DONE.md 自体を直して表してください。なお、その 2 回とも、不合格を受けた AI は、まず人に判断を返して終わろうとしては止められ、その後に、頼まれていた範囲の外の変更を自分で元に戻して通しました。DONE.md と頼みがぶつかる時は、終わった後に何が戻されたかも見てください。
- `git diff HEAD` は、まだ git に登録していない新しいファイルを含みません。新しいファイルが主な仕事なら、値の計算に含める工夫が要ります。
- 公式の 8 回の上限は、Claude が道具を呼ぶたびに数え直されます。見る役を呼ぶ・直す、も道具の呼び出しなので、この形では上限はほぼ安全網になりません。往復が続くなら、人に戻してください。
- 逆に、AI が道具を呼ばずに返事だけを返している間は、止めの数は数え直されません。対話の会話で何も足さずに入れた実走では、見る役が背景で動く間に 14 秒で 4 回止まり、その間に AI が道具を呼んだのは 2 回だけでした。見込みですが (試していません。見る役の道具の呼び出しが数え直しに入るかも確かめていません)、見る役の確かめが長くかかり、AI が返事だけを返し続けると、判定が出る前に 8 回の上限に当たり、合格なしで会話が終わるかもしれません。対話で使うなら、上の 3 行を足してください。
- script 自身が落ちると (読めない入力など)、終了コードが 0 でも 2 でもなくなり、止めずに通ります。公式の hooks 文書は、hook が落ちた時も止める `onFailure: "block"` について、Stop hook には効かないと書いています。構文エラーを入れた script とこの設定で試しても、止まりませんでした。入れた後に script へわざと構文エラーを入れ、止まらずに通る事を 1 回見ておいてください (見たら元に戻してください)。
- git の外や、まだ 1 回も commit していない repo では差分が取れず、そのまま通ります。
- 直していない変更が作業場に残っている間は、ただの質問への返事でも、終わるたびに見る役を求められます。変更が小さい仕事には入れない方が楽です。

見る役を置いても、完了の条件そのものが間違っていれば、作る役も見る役も同じ誤った条件で合格させます。機械で確かめられない質では見る役の判断も揺れ、同じ model なら作る役と同じ盲点を持ち、渡した道具で見えない物は見えません。1 行の直しや使い捨ての試しには要りません。

## この repo の中身

- `template/ja/` — 日本語の部品。解説の記事の code block と一字一句同じです。
- `template/en/` — 英語の部品。文字列 (DONE.md の文・見る役の指示・止める理由の文・コメント) だけを英語にし、logic は同じです。
- 部品を `template/` の下に置いているので、この repo 自身を Claude Code で開いても部品は効きません。`template/` の下で claude を起動しないでください。

## 書き手

株式会社 Automate & Augment (A&A) 代表 桧原和也

## License

MIT。[LICENSE](LICENSE) を見てください。
