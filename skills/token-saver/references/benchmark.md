# Does the pack contain the answer?

Size saved is not a useful score. It only compares the budget with the size of the folder: version 2 of this skill reported 89% saved, and gave 88.7% for the query "zebra trombone quasar" too.

So the test asks the question that matters. Sixteen questions were written about the 68-file version 2 repository, each with an exact phrase that a correct answer needs. A question counts only if that phrase is in the pack.

| Budget | Version 2 | Version 3 | Whole repository |
|---|---|---|---|
| 2,000 tokens | 1 of 16 | 13 of 16 | |
| 4,000 tokens | 7 of 16 | 15 of 16 | |
| 8,000 tokens | 11 of 16 | 16 of 16 | |
| about 68,000 tokens | | | 16 of 16 |

What changed: version 2 ranked whole files and filled the budget with the first few. Version 3 ranks passages and gives rare words more weight.

## Read this with care

- One repository, English, mostly documentation, and the same author wrote the questions and the tool. Expect less on your files.
- Token counts are estimates, not billing.
- It matches words, not meaning. A question worded unlike the files will miss.
- It shows the answer was available, not that a model then used it well.
- It was not compared with an agent that can search. Such an agent should search.

`tests/test_token_saver.py` in the repository runs a smaller version against the current files.
