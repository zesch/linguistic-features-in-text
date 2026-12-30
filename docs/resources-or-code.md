# Resources or code?

LiFT was built to keep generic feature extraction in the code and linguistic knowledge in the [shared resources](../shared_resources/resources). This page describes where we draw that line, and why.

**The test: if a linguist could check it without reading code, it belongs in the resources. Otherwise it is code, and linguists check it through example sentences.**

## Where things go

| What | Where | Example |
|---|---|---|
| Lists of words, tags or labels | Resources | Finite verb tags for German, English and Slovenian |
| Decisions based on known facts about a clause or text | Resources, as a decision table | Which clauses count as `VEND_core` |
| Sentences with the expected result | Resources | "Ob er morgen kommt?" is `VEND_peri` |
| Counts, ratios and averages | Code, for all languages | Number of finite verbs per sentence |
| Analysis of structure or context | Code | Finding the middle field, or the type of a clause |
| Details of a parser or tagset, beyond simple lists | Code | Which node the parser treats as the head of a clause |

## Why not everything can be a resource

Lists work well when a feature counts the things on a list. Adding a language then only takes a new file.

They do not work when the linguistics depends on structure or context, as in German word order. Rules for this ended up in Python, where linguists could hardly write or even check them. Mistakes stayed unnoticed: in the rules for the verb stages, comments and code contradicted each other.

Putting such logic into resource files as free-form rules does not solve this. It creates a second programming language that is harder to test than Python.

AI tools make writing code cheaper, so avoiding code matters less than it used to. Checking has become the bottleneck, so it matters more that linguists can check what the code does.

## Rules in three layers

1. **Facts, in code.** The code works out facts about each clause, such as "the finite verb is in the right bracket". Every fact has a name and a definition that a linguist understands.
2. **Decisions, in a table.** The table says what the facts mean. The first row that fits gives the result.
3. **Examples, as sentences with expected results.** Every row has at least one. The check shows which row decided, so a wrong result can be traced.

The German stage `VEND` is the first rule built this way, as a pilot. See the [description of its tables](../shared_resources/resources/stage/README.md).

### Limits of the tables

- Tables contain only named facts and simple values, no expressions. If a decision needs more, add a fact in the code.
- Tables are for classification. The analysis behind the facts stays in code.

## More languages

- **Lists, tables and examples** are separate for each language.
- **Features based on tree structure**, such as tree depth or dependency length, can be shared between languages if they use Universal Dependencies instead of a scheme for one language, such as TIGER.
- **Facts specific to a language**, such as topological fields, need code for that language, or for a group such as the verb-second languages. The name of the module should make this clear.
- **To search for patterns in trees**, look at an existing query language such as [Grew](https://grew.fr) before inventing one.

## Not there yet

- The stages `ADV`, `SVO`, `INV` and `SEP` are still rules in Python. Whether they get tables depends on whether linguists can work with the one for `VEND`.
- `py_lift/syntax.py` only supports German and contains tag lists that belong in the resources.
- Many resource files contain only a few tags. They could be grouped into one file per language and tagset.
- Most features have no example sentences with expected results.
- New examples for the stages need a syntactic analysis, for which LiFT has no parser yet ([#60](https://github.com/zesch/linguistic-features-in-text/issues/60)).
