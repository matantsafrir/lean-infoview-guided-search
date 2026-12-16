# Qwen2.5-Coder-3B tokenization audit

Tokenizer: `Qwen/Qwen2.5-Coder-3B`.

Training format:

```text
{Lean code}

<INFOVIEW>
{Infoview target}<EOS>
```

The loss will be applied only to the Infoview target and EOS token, not to the Lean-code prompt.

## Overall lengths

| Portion | Median | p90 | p95 | p99 | Maximum |
|---|---:|---:|---:|---:|---:|
| Prompt | 173 | 298 | 357 | 504 | 790 |
| Target + EOS | 159 | 367 | 464 | 727 | 4,151 |
| Combined | 336 | 634 | 772 | 1,122 | 4,429 |

## Combined-length coverage

| Limit | Fits | Exceeds | Coverage |
|---:|---:|---:|---:|
| 1,024 | 189,314 | 2,860 | 98.51% |
| 2,048 | 192,022 | 152 | 99.92% |
| 4,096 | 192,172 | 2 | 100.00% |
| 8,192 | 192,174 | 0 | 100.00% |
| 16,384 | 192,174 | 0 | 100.00% |
| 32,768 | 192,174 | 0 | 100.00% |

## Longest examples

- `positive:66467496b6fbbe423847` (train): 4,429 tokens
- `positive:d8685d3db6b4484dbf21` (train): 4,147 tokens
- `positive:d71630a3a87279fb9139` (train): 3,610 tokens
- `positive:046189b749372d97212d` (train): 3,604 tokens
- `positive:3fa1298a722b6d29728f` (train): 3,602 tokens
- `positive:caf32f76ad87dcb48c09` (train): 3,563 tokens
- `positive:267b61220a9d5f3c21cc` (train): 3,547 tokens
- `positive:6e5924f600cb7208aac7` (train): 3,524 tokens
- `positive:6e6f9f9b266596a2b34f` (train): 3,522 tokens
- `positive:a1d37d7a4dc47946346a` (train): 3,508 tokens
- `positive:a39b04ccf814fdd9093e` (train): 3,344 tokens
- `positive:1b8ab3edcf4e54eb2b67` (train): 3,317 tokens
- `positive:a0aa2f900d23b234496f` (train): 3,305 tokens
- `positive:beda4a79d0fcac3b4f68` (train): 3,291 tokens
- `positive:15f6ec31e4bd17b1dfdd` (train): 3,278 tokens
- `positive:b9214e5da85aab3a7f05` (train): 3,196 tokens
- `positive:7588243d7517de9302cf` (train): 3,192 tokens
- `positive:5ea9cf30cd5327eb94ab` (train): 3,191 tokens
- `positive:cd5aa3b0cff74440f2a5` (train): 3,190 tokens
- `positive:546c704ed6228a68fb07` (train): 3,178 tokens
