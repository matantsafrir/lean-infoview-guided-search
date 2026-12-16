# Active goals versus input length

This audit asks whether the length of the Lean input is a shortcut for predicting whether any active goals remain.

An example is labeled **active** when its Lean-supplied target begins with `<GOALS>`, and **no goals** when it begins with `<NO_GOALS>`. Length is measured in Qwen prompt tokens, including the constant `<INFOVIEW>` prompt separator.

## Class balance

| Split | Examples | Active | No goals | Active rate |
|---|---:|---:|---:|---:|
| train | 156,113 | 82,517 | 73,596 | 52.9% |
| validation | 17,549 | 9,096 | 8,453 | 51.8% |
| test | 18,512 | 9,978 | 8,534 | 53.9% |

## Length distributions

| Split | Source | Status | Count | Median | p25 | p75 | p90 | Mean |
|---|---|---|---:|---:|---:|---:|---:|---:|
| train | all | Active | 82,517 | 182 | 141 | 243 | 324 | 204.5 |
| train | all | No goals | 73,596 | 167 | 133 | 216 | 273 | 182.6 |
| train | positive | Active | 60,724 | 192 | 146 | 257 | 344 | 215.2 |
| train | positive | No goals | 62,508 | 167 | 133 | 217 | 276 | 183.4 |
| train | reprover | Active | 21,793 | 160 | 130 | 206 | 260 | 174.7 |
| train | reprover | No goals | 11,088 | 165 | 134 | 210 | 262 | 178.3 |
| validation | all | Active | 9,096 | 171 | 134 | 222 | 292 | 189.0 |
| validation | all | No goals | 8,453 | 158 | 126 | 200 | 252 | 172.6 |
| validation | positive | Active | 6,474 | 178 | 140 | 234 | 313 | 198.2 |
| validation | positive | No goals | 7,244 | 158 | 125 | 201 | 251 | 172.5 |
| validation | reprover | Active | 2,622 | 156 | 124 | 193 | 248 | 166.3 |
| validation | reprover | No goals | 1,209 | 160 | 131 | 199 | 253 | 173.0 |
| test | all | Active | 9,978 | 177 | 142 | 234 | 304 | 199.2 |
| test | all | No goals | 8,534 | 161 | 129 | 203 | 258 | 174.9 |
| test | positive | Active | 7,353 | 183 | 145 | 243 | 319 | 206.7 |
| test | positive | No goals | 7,124 | 159 | 128 | 203 | 259 | 174.6 |
| test | reprover | Active | 2,625 | 165 | 136 | 209 | 261 | 178.0 |
| test | reprover | No goals | 1,410 | 167 | 137 | 203 | 249 | 176.6 |

## Correlation

The correlation uses `active = 1`. A negative value means shorter inputs are more likely to have active goals; zero means no linear relationship.

| Split | All | Positive Mathlib | ReProver |
|---|---:|---:|---:|
| train | 0.125 | 0.175 | -0.025 |
| validation | 0.108 | 0.163 | -0.049 |
| test | 0.146 | 0.185 | 0.010 |

## Length-only control

The best single-threshold rule fitted on training data is: **predict active above 207 tokens**.

Balanced accuracy is the average accuracy on the two classes; 50% is chance.

| Split | Accuracy | Balanced accuracy |
|---|---:|---:|
| train | 54.1% | 55.0% |
| validation | 53.8% | 54.6% |
| test | 54.0% | 55.6% |

## Length bins

The bin boundaries are fixed from training-data quantiles and then applied unchanged to validation and test.

### Train

| Prompt tokens | Active | No goals | Active rate | Length-matched records |
|---|---:|---:|---:|---:|
| ≤ 110 | 7,314 | 8,632 | 45.9% | 14,628 |
| 111–129 | 7,423 | 8,073 | 47.9% | 14,846 |
| 130–144 | 7,881 | 8,185 | 49.1% | 15,762 |
| 145–158 | 7,740 | 7,911 | 49.5% | 15,480 |
| 159–174 | 7,666 | 7,497 | 50.6% | 14,994 |
| 175–193 | 7,807 | 7,629 | 50.6% | 15,258 |
| 194–217 | 8,288 | 7,715 | 51.8% | 15,430 |
| 218–246 | 8,515 | 6,750 | 55.8% | 13,500 |
| 247–302 | 9,402 | 6,254 | 60.1% | 12,508 |
| > 302 | 10,481 | 4,950 | 67.9% | 9,900 |

### Validation

| Prompt tokens | Active | No goals | Active rate | Length-matched records |
|---|---:|---:|---:|---:|
| ≤ 110 | 957 | 1,126 | 45.9% | 1,914 |
| 111–129 | 1,026 | 1,193 | 46.2% | 2,052 |
| 130–144 | 897 | 1,070 | 45.6% | 1,794 |
| 145–158 | 896 | 853 | 51.2% | 1,706 |
| 159–174 | 1,008 | 916 | 52.4% | 1,832 |
| 175–193 | 966 | 887 | 52.1% | 1,774 |
| 194–217 | 896 | 797 | 52.9% | 1,594 |
| 218–246 | 773 | 655 | 54.1% | 1,310 |
| 247–302 | 869 | 522 | 62.5% | 1,044 |
| > 302 | 808 | 434 | 65.1% | 868 |

### Test

| Prompt tokens | Active | No goals | Active rate | Length-matched records |
|---|---:|---:|---:|---:|
| ≤ 110 | 915 | 1,100 | 45.4% | 1,830 |
| 111–129 | 806 | 1,079 | 42.8% | 1,612 |
| 130–144 | 950 | 993 | 48.9% | 1,900 |
| 145–158 | 983 | 939 | 51.1% | 1,878 |
| 159–174 | 1,141 | 971 | 54.0% | 1,942 |
| 175–193 | 1,112 | 956 | 53.8% | 1,912 |
| 194–217 | 994 | 840 | 54.2% | 1,680 |
| 218–246 | 931 | 617 | 60.1% | 1,234 |
| 247–302 | 1,117 | 544 | 67.2% | 1,088 |
| > 302 | 1,029 | 495 | 67.5% | 990 |

## Capacity of a matched probe dataset

These counts show how many existing examples could be retained while taking equal active/no-goal counts inside each length bin. The stricter column also matches the source type.

| Split | Length matched | Length + source matched |
|---|---:|---:|
| train | 142,306 (91.2%) | 126,942 (81.3%) |
| validation | 15,888 (90.5%) | 14,106 (80.4%) |
| test | 16,066 (86.8%) | 14,986 (81.0%) |

## How to read this audit

- If the active rates vary greatly across length bins and the length-only balanced accuracy is well above 50%, length is a useful shortcut.
- The matched-capacity table tells us how much data can be used in a probe experiment without allowing class-specific length distributions.
- This audit measures correlation. It does not by itself show that the language model actually uses length.
