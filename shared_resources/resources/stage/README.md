# Decision tables for the stages

The code works out facts about each clause. The table decides what these facts mean. So far this exists for German `VEND` (verb-final order).

| File | Content |
|---|---|
| `de/VEND_rules.tsv` | The decision table |
| `de/VEND_examples.tsv` | Sentences with the expected result |
| `de/VEND_examples.conllu` | The syntactic analysis of these sentences |

The `.tsv` files can be edited in a spreadsheet program. Save them as tab-separated text in UTF-8.

## Changing the table

- The first row that fits decides the result, so the order of the rows matters.
- `any` means that the fact does not matter for this row.
- Rows whose comment starts with `OPEN` still need a decision.

After a change, run this in the folder `py_lift`:

    python -m py_lift.stage.check_rules

It shows the facts, the row and the result for every example, and every example whose result differs from the expected one. It also reports misspelled values, cases that no row covers, and rows that can never apply.

## Adding an example

Add a line to `VEND_examples.tsv`: the sentence, the finite verb, and the expected result. The words and punctuation marks of the sentence are separated by spaces. The sentence also needs an analysis in `VEND_examples.conllu`, with parts of speech (STTS and universal), Universal Dependencies and topological fields. LiFT does not contain a parser for these, so ask a developer for help if you do not have one.

## Facts

| Fact | Value | Meaning |
|---|---|---|
| `verb_final` | `yes` | The finite verb is in the right sentence bracket (VC). |
| | `no` | It is somewhere else. |
| `verb_final_allowed` | `yes` | The clause has a subordinator ("dass", "ob", "weil"), another element in the C field, or is a relative clause. |
| | `no` | It has none of these. |
| `middle_field` | `empty` | No constituent of the clause is in the middle field (MF). |
| | `subject` | The only constituent is a nominal subject: dass *er* kommt. |
| | `clausal_subject` | The only constituent is a clause used as subject: dass, *wer krank ist*, leidet. |
| | `other` | Anything else, including a subject together with other constituents. A predicative noun or adjective counts as a constituent: dass *er* *krank* ist. |
| `opening` | `yes` | The C field or the left bracket (LK) is filled. |
| | `no` | Both are empty. |
| `predicate` | `verb` | The main predicate is a verb in the right bracket. |
| | `copular` | The main predicate is a noun, adjective or similar in the middle field or C field, or the clause only has "sein" or "werden". |
| | `other` | Neither of the two. |
| `clause` | `main` | The clause is the root of the sentence, for example a free-standing "Ob er morgen kommt?". |
| | `subordinate` | Any other clause, including the second of two coordinated main clauses. |

## Results

| Result | Meaning |
|---|---|
| `VEND_core` | Typical use |
| `VEND_peri` | Less typical, but valid use |
| `VEND_noev` | Not enough evidence |
| `VEND_zero` | No verb-final order |
| `VEND_anti` | Correctly avoided |
| `NO_VEND` | Missing, although required |
| `!VEND` | Used, although not allowed |
