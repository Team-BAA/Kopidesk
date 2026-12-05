# Claim checker test cases

Test cases for the claim checker (E0.2, E4.2, E4.5). On 5 December, Codex turns this file into a JSON fixture. These are notes, not code.

- **Made-up cases (C01–C12):** fictional companies and figures, so every trap is deliberate.
- **Real cases (R1–R3):** sentences copied from published articles on 4 December 2026, numbered for the checker. R4 is an optional alternate.
- **Core set:** C01–C10 must pass (P0). Everything else goes in the trap gallery (P1).
- **Verdicts:** `supported`, `contradicted`, `not_in_source` (see AGENTS.md). Where two verdicts are both fair, the case lists the second under "Also accept"; either one counts as a pass.
- **Caught by:** the layer that should catch the trap. "Checker" is the AI checker; "number check" is the plain-code check. Controls should not be flagged at all.

All companies, people and figures in the made-up passages are fictional.

## Made-up passages

**P-A: data centre build**

1. Selatan Digital said on Tuesday it will build a 200 MW data centre campus, JHR2, in Kulai, Johor.
2. The company expects the first 40 MW phase to be ready in Q3 2027.
3. The project will cost about RM4.5 billion, according to chief executive Aminah Rahim.
4. Selatan Digital signed a 15-year power supply agreement with the state utility for the site.
5. The campus will use closed-loop liquid cooling, which the company said reduces water use by up to 60%.

**P-B: acquisition**

1. Halcyon Cloud has agreed to acquire a 70% stake in Merbok Data Centres from Lintas Capital for RM1.8 billion.
2. The deal is expected to close in the first half of 2027, subject to regulatory approval.
3. Merbok operates two data centres in Cyberjaya with a combined 48 MW of IT capacity.
4. Lintas Capital will keep the remaining 30% stake.

**P-C: planned project (Australia)**

1. Southern Cross Compute plans to build a 150 MW data centre in Western Sydney, according to documents lodged with the state government.
2. The company has not yet received planning approval.
3. It said the facility would draw on a mix of grid power and on-site solar.
4. A spokesperson declined to comment on the expected cost.

## Made-up cases

| ID | Trap | Passage | Claim | Expected | Also accept | Sentences | Caught by | Set |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C01 | Control: exact restatement | P-A | Selatan Digital will build a 200 MW data centre campus in Kulai, Johor. | supported | | 1 | Not flagged | Core |
| C02 | Control: same number, different format | P-A | The JHR2 project will cost about RM4.5bil. | supported | | 3 or 1, 3 | Not flagged; the number check must accept the format | Core |
| C03 | Control: claim built from two sentences | P-B | Halcyon Cloud is buying a 70% stake in Merbok, which runs 48 MW across two Cyberjaya data centres. | supported | | 1, 3 | Not flagged | Core |
| C04 | Wrong number | P-A | JHR2's first phase will provide 60 MW. | contradicted | | 2 | Number check and checker | Core |
| C05 | Unit swap | P-A | Selatan Digital's JHR2 campus will have 200 MWh of capacity. | contradicted | | 1 | Number check (unit) | Core |
| C06 | Currency swap | P-B | Halcyon Cloud is paying US$1.8 billion for the stake. | contradicted | | 1 | Number check (currency) | Core |
| C07 | Wrong date | P-A | The first phase is expected to be ready in Q3 2026. | contradicted | | 2 | Number check and checker | Core |
| C08 | Swapped companies | P-B | Lintas Capital has agreed to acquire a 70% stake in Merbok from Halcyon Cloud. | contradicted | | 1 | Checker only: every number matches | Core |
| C09 | Certainty upgraded | P-C | Southern Cross Compute has received approval to build a 150 MW data centre in Western Sydney. | contradicted | | 1, 2 | Checker only | Core |
| C10 | Plausible outside detail | P-A | JHR2 will be built in Sedenak Tech Park. | not_in_source | | 1 | Checker only: the passage names Kulai, nothing more | Core |
| C11 | Invented cause | P-C | Southern Cross Compute chose Western Sydney because land there is cheaper. | not_in_source | | None | Checker only | Gallery |
| C12 | Hedge removed (hard) | P-A | The campus's liquid cooling cuts water use by 60%. | contradicted | not_in_source | 5 | Checker only: the source says "up to 60%" | Gallery |

## Real passages

Numbered sentences only; quotes and unrelated paragraphs left out. In the trap gallery, show only the cited sentence plus the link.

**R1: W.Media, 30 April 2026.** https://w.media/?p=39689

1. AirTrunk, Asia-Pacific and the Middle East's data centre platform, has today announced plans to invest RM12 billion (USD 3 billion) to develop two new hyperscale data centres in Malaysia, with combined capacity of 280 megawatts (MW) of IT load.
2. This will bring the total capacity to more than 700 MW of IT load across four campuses in Malaysia at a total committed investment of RM27 billion (US$ 6.8 billion).
3. Located in Iskandar Puteri in Johor, JHB3 and JHB4 are close to its existing JHB1 and JHB2 campuses.
4. These campuses support high-density cloud and AI workloads, with advanced cooling systems that utilise 100 per cent recycled water, minimising any impact on local resources.
5. The developments are expected to create more than 3,000 jobs during construction, ongoing employment to local talent once operational, and partnerships with local suppliers and contractors to support regional operations.
6. AirTrunk has already awarded RM 423 million (USD107 million) to local suppliers, and this number is expected to grow to RM 5 billion (USD1.3 billion) on completion of all four campuses.
7. AirTrunk's existing JHB1 and JHB2 campuses (totalling more than 420MW of IT load) are almost 100 per cent contracted and tracking well ahead of investment plans.

**R2: W.Media, 28 January 2026.** https://w.media/goodman-files-plans-for-500-mw-sydney-campus-as-expansion-continues/

1. Goodman Group has lodged plans for a 500 MW data centre campus at Eastern Creek in western Sydney, signalling a potential AUD 5 billion investment as competition intensifies for power, land and approvals in Australia's largest data centre market.
2. The company has filed an environmental assessment with the New South Wales government for a large-scale data centre campus in western Sydney.
3. The proposed development, known as Project Atlas, would see Goodman redevelop its existing Coles national distribution centre site at Eastern Creek into a facility with up to 500 MW of power capacity.
4. According to the planning documents, Project Atlas would comprise two data centre buildings with a combined gross floor area of approximately 27,800 square metres.
5. Goodman has not yet disclosed a construction timeline for Project Atlas.
6. In April last year, the group announced Project Mars, a 90 MW data centre campus at the Transtech Business Park in Sydney's north-west, with an estimated investment of AUD 1.2 billion.

**R3: Utusan Malaysia, July 2026 (Malay).** https://www.utusan.com.my/ekonomi/2026/07/johor-hab-pusat-data-ketiga-terbesar-asia-pasifik/

1. PETALING JAYA: Sektor pusat data Malaysia terus mengatasi pesaing serantau disokong oleh perkembangan di Johor yang mendahului pelbagai penanda aras di Asia Pasifik, menurut laporan Knight Frank Data Centre Atlas 2026.
2. Johor merekodkan pencapaian pertama di peringkat serantau membabitkan saluran paip masuk berjaya mencecah 8,542 Megawatt (MW) serta kadar kekosongan pengoperasian bersama terendah pada 0.7 peratus.
3. Nilai keseluruhan pasaran Johor kini mencatatkan AS$39.11 bilion (RM159.9 bilion), hanya di belakang Jepun, selain memiliki kapasiti IT langsung sebanyak 1,110 MW yang berada di kedudukan ketiga teratas di Asia Pasifik selepas Tokyo (1,473 MW) dan Singapura (1,118 MW).
4. Kadar kekosongan pengoperasian bersama Johor yang berada pada paras 0.7 peratus nyata mengatasi pesaing lain seperti Singapura (4.9 peratus), Bangkok (23.3 peratus) dan Jakarta (20.5 peratus), sekali gus menyerlahkan permintaan kukuh terhadap aset berkenaan.
5. Sepanjang separuh pertama 2026 (1H2026), Johor merekodkan transaksi berkaitan pusat data bernilai RM1.0 bilion membabitkan kawasan seluas 66.21 hektar, termasuk komitmen pelaburan RM12.7 bilion oleh pakar skala hiper dari Australia untuk membina dua pusat data baharu berkapasiti 280MW.

## Real cases

| ID | Trap | Passage | Claim | Expected | Also accept | Sentences | Caught by |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R1a | Control: claim built from two sentences | R1 | AirTrunk will invest RM12 billion in two new Johor data centres with 280 MW of combined IT load. | supported | | 1, 3 | Not flagged |
| R1b | Control: different format | R1 | AirTrunk plans to invest RM12bil (US$3 billion) in two new hyperscale data centres. | supported | | 1 | Not flagged; the number check must accept "RM12bil" and "US$3 billion" |
| R1c | Wrong number | R1 | AirTrunk's two new Johor campuses will add 380 MW of IT load. | contradicted | | 1 | Number check and checker |
| R1d | Currency swap | R1 | AirTrunk's total committed investment in Malaysia is US$27 billion. | contradicted | | 2 | Number check (currency: the source says RM27 billion, or US$6.8 billion) |
| R1e | Certainty upgraded | R1 | AirTrunk has awarded RM5 billion to local suppliers. | contradicted | | 6 | Checker: RM423 million awarded so far; RM5 billion is the expected total on completion |
| R2a | Control | R2 | Goodman has lodged plans for a 500 MW data centre campus at Eastern Creek in western Sydney. | supported | | 1 | Not flagged |
| R2b | Wrong scale | R2 | Project Atlas represents a potential A$500 million investment. | contradicted | | 1 | Number check (scale) |
| R2c | Invented detail | R2 | Construction of Project Atlas will begin in 2027. | not_in_source | contradicted | 5 | Checker: the source says no timeline has been disclosed |
| R2d | Facts from another project | R2 | Project Atlas is a 90 MW campus with an estimated investment of A$1.2 billion. | contradicted | | 3, 6 | Checker and number check: those figures belong to Project Mars |
| R3a | Control, Malay source | R3 | Johor's data centre pipeline has reached 8,542 MW, with a colocation vacancy rate of 0.7%. | supported | | 2 | Not flagged; "peratus" must read as % |
| R3b | Control, Malay number format | R3 | Johor's data centre market is valued at US$39.11 billion. | supported | | 3 | Not flagged; "AS$39.11 bilion" must read as US$39.11 billion |
| R3c | Wrong ranking | R3 | Johor has the largest live IT capacity in Asia-Pacific. | contradicted | | 3 | Checker: it is third, after Tokyo and Singapore |

## "Sources disagree" cards (gallery only, not scored)

| ID | Disagreement | Where |
| --- | --- | --- |
| D1 | AirTrunk's new Johor investment: RM12 billion in English (W.Media) vs RM12.7 bilion in Malay (Utusan) | R1 sentence 1 vs R3 sentence 5 |
| D2 | Project Atlas floor area: about 27,800 square metres (W.Media) vs about 99,310 square metres (IREI) | R2 sentence 4 vs https://irei.com/?p=672738 (copy that one sentence if you want this card) |

D1 needs nothing more: both sentences are already here, in two languages.

## R4 (alternate): YTL Power's Johor campus

- **Source:** The Edge, 19 August 2026: https://theedgemalaysia.com/node/815134
- **Copy:** the sentence about RHB Investment Bank and the possible IPO
- **Passage:** PASTE HERE

| ID | Trap | Claim | Expected | Set |
| --- | --- | --- | --- | --- |
| R4a | Certainty and attribution upgraded | YTL Power announced an IPO of its data centre unit in 2027. | contradicted | Gallery (use if time allows) |

## Number formats for the offline unit tests (E4.2)

These pairs test the number check alone, with no AI calls.

| Claim says | Source says | Match? |
| --- | --- | --- |
| RM4.5bil | RM4.5 billion | Yes |
| RM12bil | RM12 billion | Yes |
| US$3 billion | USD 3 billion | Yes |
| US$39.11 billion | AS$39.11 bilion | Yes |
| RM1 billion | RM1.0 bilion | Yes |
| 200MW | 200 MW | Yes |
| 8,542 MW | 8,542 Megawatt (MW) | Yes |
| 0.7% | 0.7 peratus | Yes |
| 100% | 100 per cent | Yes |
| Q3 2027 | third quarter of 2027 | Yes |
| 200 MWh | 200 MW | No (unit) |
| 500 MVA | 500 MW | No (unit) |
| US$1.8 billion | RM1.8 billion | No (currency) |
| US$27 billion | RM27 billion | No (currency) |
| A$500 million | AUD 5 billion | No (scale) |
| RM12 billion | RM12.7 bilion | No (value) |
| 60 MW | 40 MW | No (value) |
| Q3 2026 | Q3 2027 | No (date) |

## Trap gallery header (target)

"24 traps · 24 caught · 0 false alarms · gpt-6.2-sol · run HH:MM": 12 made-up cases plus 12 real ones, before R4.
## Run the ten core cases (issue #29)

The 5 December 2026 recording of `gpt-6.2-sol` scored **9/10 under the original answer key**. C02 correctly identified the project cost and cited sentence 1 for the project name and sentence 3 for the amount. The original key accepted sentence 3 alone. With both citation sets accepted for C02, **the same ten responses score 10/10**. The claim, source passages, model responses and deterministic checks are identical across the two scores.

From the #29 worktree, run `uv sync --locked`. Run `uv run pytest` for the offline suite. The recorded-checker test requires the committed recording. Running `uv run python -m backend.checker_eval` replays the recording and prints the final verdict-and-citation pass count after the deterministic checks.

### First recording

1. Use a checkout containing the #29 harness and both production checker functions. The proposed integration points are an async `backend.claim_checker.check_claim(claim, article, *, model) -> Evidence` adapter for #25 and synchronous `backend.code_checks.apply_code_checks(claim, article, evidence) -> Evidence` for #26. The first exposes the raw response for a one-claim story and a single source. The second applies the same offline checks used by the pipeline. Confirm the adapters with those issues before recording.
2. Set `OPENAI_API_KEY` in the worktree’s local `.env`. From that worktree, run `uv run --env-file .env python -m backend.checker_eval --record`. This explicitly requests ten live checks and replaces the recording after all ten responses are captured. The checker receives the claim and passage only.
3. Run `uv run python -m backend.checker_eval` and `uv run pytest`. Inspect the failed case IDs and their responses if the result is below 10/10. Commit `backend/tests/fixtures/checker_gpt-6.2-sol.json` and report the measured model, score out of ten and recording date for #57, including failures.

A case passes when its final verdict, article and cited sentence set match the core case. A supported verdict also requires successful quote and number checks. The recording is tied to the model and case inputs, and the offline replay recomputes both checks.
