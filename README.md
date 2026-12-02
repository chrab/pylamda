# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/chrab/pylamda/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                        |    Stmts |     Miss |   Branch |   BrPart |   Cover |   Missing |
|---------------------------- | -------: | -------: | -------: | -------: | ------: | --------: |
| src/pylamda/\_\_init\_\_.py |       17 |        2 |        0 |        0 |     88% |     50-51 |
| src/pylamda/\_\_main\_\_.py |        3 |        3 |        0 |        0 |      0% |       3-7 |
| src/pylamda/bib.py          |      579 |       38 |      280 |       15 |     93% |431-\>426, 461, 468, 622, 639-640, 646-\>exit, 669-677, 682, 685-694, 698-699, 703, 707-714, 993, 1009-\>1008, 1016, 1047-\>1051, 1068-1069, 1071-\>1073, 1087-\>1083, 1112-\>1107, 1150-\>1154, 1156, 1158 |
| src/pylamda/catalogue.py    |      198 |        5 |       62 |        3 |     97% |163, 258, 283, 458-459 |
| src/pylamda/cli.py          |      473 |       22 |      162 |        9 |     95% |342-344, 545-547, 555-\>558, 561-566, 568-\>570, 591-593, 596-597, 615-617, 625, 674-\>676, 758, 760, 763-\>755 |
| src/pylamda/combine.py      |      268 |        6 |      104 |        6 |     97% |211, 298, 301, 400, 437-\>439, 684-685 |
| src/pylamda/compare.py      |      464 |        8 |      162 |       14 |     96% |152, 191, 381-\>379, 611-\>613, 614, 616, 636-\>641, 642, 670, 802, 926, 927-\>936, 1033-\>1037, 1040-\>1049 |
| src/pylamda/fix.py          |      470 |       19 |      232 |       19 |     94% |158, 161, 197-\>201, 203, 241-\>234, 328-\>325, 334-\>331, 356, 401, 438, 457, 488, 490-\>492, 512, 514-\>516, 587-\>586, 655, 701, 721, 893-899 |
| src/pylamda/formula.py      |       36 |        2 |       16 |        2 |     92% |    64, 73 |
| src/pylamda/model.py        |      145 |        2 |       26 |        5 |     96% |451-\>453, 454, 457-\>466, 467, 471-\>470 |
| src/pylamda/reader.py       |      313 |        4 |      112 |        7 |     97% |210, 216, 290, 409-\>411, 436-\>438, 438-\>440, 517 |
| src/pylamda/references.py   |       61 |        0 |       26 |        4 |     95% |74-\>70, 77-\>76, 98-\>97, 124-\>126 |
| src/pylamda/refsearch.py    |      416 |       68 |      176 |       16 |     81% |214-229, 244-\>235, 256-\>258, 261, 269, 336-\>338, 349-\>352, 357-363, 369, 409, 451-452, 454-455, 486-489, 492-493, 497, 517, 523-\>exit, 625-648, 724-731 |
| src/pylamda/summary.py      |      133 |        3 |       38 |        8 |     94% |166-\>168, 170-\>175, 180, 183, 350-\>365, 361-\>363, 363-\>365, 400 |
| src/pylamda/verify.py       |      397 |        4 |      172 |        7 |     98% |186, 253, 453-\>471, 511-\>513, 695, 698, 715-\>686 |
| src/pylamda/writer.py       |       77 |        0 |       36 |        2 |     98% |136-\>140, 138-\>140 |
| **TOTAL**                   | **4086** |  **186** | **1604** |  **117** | **94%** |           |

1 file skipped due to complete coverage.


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/chrab/pylamda/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/chrab/pylamda/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/chrab/pylamda/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/chrab/pylamda/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2Fchrab%2Fpylamda%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/chrab/pylamda/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.