# Goal-count probe plan

> At which layers can a linear classifier distinguish zero, one, or multiple active Lean goals, and how does this differ between the base and SFT models?

Labels are counted directly from Lean's normalized Infoview target. No language model assigns the labels.

| Dataset | Examples | Zero | One | Multiple |
|---|---:|---:|---:|---:|
| Validation | 17,549 | 8,453 | 8,387 | 709 |
| Natural test | 18,512 | 8,534 | 9,011 | 967 |
| Length/source-matched test | 2,742 | 914 | 914 | 914 |

The natural test is primary. The smaller matched test contains the same number of all three classes at each retained combination of exact prompt-token length and source type.

Matched-test retention: **14.8%**.
