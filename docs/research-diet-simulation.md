# Research: simulating diet effects on body composition (December 2026)

Question (owner, 2026-12-07): can a diet be simulated for a given person, from body type and genetic
predisposition, and shown on the tissue animation (fat and lean distribution)? Which models exist, how detailed are
they, and what does the gut microbiome add?

How this was gathered: web searches on 2026-12-07, reading abstracts, trial registries and summaries. Full papers
were not read unless stated. Numbers marked (secondary) come from news or review coverage, not the paper itself.

## Bottom line

| Level | What can be predicted | Evidence | Usable now? |
|---|---|---|---|
| Whole body, over time | weight, fat mass, fat-free mass per day from intake and activity | validated on group averages (CALERIE, clinics); published equations | yes |
| Fat vs lean split of a loss | share of loss that is lean; effect of protein and resistance training | meta-analyses, drug trial models | partly (average rules) |
| Regions (trunk, legs, visceral) | how a loss divides between regions | allometric visceral rule; sex differences in trials; no dynamic regional model | rough rules only |
| Specific diet type (beyond calories) | e.g. polyphenol-rich diet and visceral or liver fat | single large trials (DIRECT-PLUS) | as labelled scenarios only |
| Gut microbiome | calories absorbed; who responds | one controlled feeding trial; mixed prediction studies | as an uncertainty band, not a predictor |
| Genetics | where fat tends to sit; baseline risk | polygenic scores explain little; RCTs find no diet-response effect | not as a diet-response input |
| Organ metabolism | metabolite fluxes per organ, with microbiome | research models, not validated for body composition | no |

The honest simulation today is: an energy-balance model for the amount of fat and lean change, average rules
for how it splits by region (personalised by the person's own DXA or tape), and the person's own weight log to
correct the model. Genetics and microbiome widen the uncertainty band rather than sharpen the prediction.

## 1. Whole-body energy-balance models

- Hall (NIH/NIDDK) model, behind the Body Weight Planner: fat mass, fat-free mass, glycogen and water over time
  from sex, age, height, weight, energy intake and physical activity; includes metabolic adaptation. Equations
  published ([Lancet web appendix](https://www.niddk.nih.gov/-/media/Files/BWP/Hall_Lancet_Web_Appendix.pdf);
  [tool page](https://niddk.nih.gov/research-funding/at-niddk/labs-branches/laboratory-biological-modeling/integrative-physiology-section/research/body-weight-planner)).
  Hall has retired; the tool is no longer developed.
- Validation: against CALERIE (2 years of calorie restriction) it simulated average weight and energy balance well
  with no refitting and did better than the Pennington predictor ([PMC6248630](https://pmc.ncbi.nlm.nih.gov/articles/PMC6248630));
  clinic cohort r 0.9 predicted vs observed loss ([PMC4149602](https://pmc.ncbi.nlm.nih.gov/articles/PMC4149602)).
  Individual error is dominated by what people actually eat.
- 2024 update by Hall: the same model explains the weight-loss plateau for diet, GLP-1 drugs and bariatric surgery;
  semaglutide lost more fat-free mass than the model predicts ([Obesity 2024](https://onlinelibrary.wiley.com/doi/full/10.1002/oby.24027)).
- Tirzepatide: a 2025 pharmacometric model with fat and fat-free mass as states predicted DXA changes it was not
  fitted to; fat fell about 3 times as much as fat-free mass ([Clin Pharmacol Ther 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12641085/)).
  Trial data: SURMOUNT-1 fat -33.9 % vs lean -10.9 % (ICER 2025 report, (secondary)
  [ICER draft](https://icer.org/wp-content/uploads/2025/09/ICER_Obesity_Draft-Report_For-Publication_090925.pdf)).
- Learning the person from their weight log: state-space (Kalman filter) versions infer actual intake and
  body-composition change from repeated weights ([Med Biol Eng Comput 2016](https://link.springer.com/article/10.1007/s11517-016-1552-3);
  [simple individual model](https://www.tandfonline.com/doi/full/10.1080/17513758.2010.508541)). No 2024-2026 update found.
  This is the practical way to personalise: the model corrects itself from the scale.

## 2. Fat vs lean, protein and training

- Protein with resistance training: +0.3 kg fat-free mass on average (49 RCTs, 1863 people); no added gain above
  ~1.6 g/kg/day; smaller with age, larger in trained people ([Morton 2018, BJSM](https://pubmed.ncbi.nlm.nih.gov/28698222/)).
- Recomposition (losing fat while gaining muscle): a deficit of ~500 kcal/day abolished fat-free mass gains in
  trained people (meta-regression cited in a 2025/2026 review,
  [PMC13757920](https://pmc.ncbi.nlm.nih.gov/articles/PMC13757920/)); a ~250 kcal deficit with 2.5 g/kg protein
  gave fat loss and lean gain ([Eur J Appl Physiol 2026](https://link.springer.com/article/10.1007/s00421-026-06209-6)).
  Limits of lean gain: [Trexler et al. 2026](https://waltersport.com/wp-content/uploads/2026/07/Fat-Free-Mass-Accretion-Limits-Targets-and-Best-Practices-Trexler-et-al.-2026.pdf).
  No validated dynamic recomposition model was found; calculators online are not evidence.

## 3. Where the fat goes

- Visceral vs subcutaneous: visceral fat is lost proportionally faster at modest loss, less so as loss grows
  (allometric model, [Hall & Hallgreen 2008](https://www.nature.com/articles/ijo200814)); percentage weight loss was
  the only factor in a [systematic review](https://pubmed.ncbi.nlm.nih.gov/18180786/); in absolute terms more
  subcutaneous fat is lost ([meta-analysis](https://www.researchgate.net/publication/313289594_Subcutaneous_fat_loss_is_greater_than_visceral_fat_loss_with_diet_and_exercise_weight-loss_promoting_drugs_and_bariatric_surgery_A_critical_review_and_meta-analysis)).
- Sex: men lose more trunk and visceral fat; leg fat loss similar
  ([12-month trial](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3407769/); [PREVIEW, 2500 people](https://ncbi.nlm.nih.gov/pmc/articles/PMC6282840));
  women may lose relatively more femoral fat, not consistently.
- Diet type beyond calories: in DIRECT-PLUS (294 people, 18 months, MRI) a polyphenol-rich "green Mediterranean"
  diet lost 14 % of visceral fat vs 6 % (Mediterranean) and 4 % (healthy diet) at similar weight loss
  ([BMC Med 2022](https://link.springer.com/article/10.1186/s12916-022-02525-8)), and more liver fat
  ([Gut](https://eprints.whiterose.ac.uk/id/eprint/214615/1/2085.full.pdf)). 5- and 10-year MRI follow-up exists, not read
  ([PMC13340449](https://pmc.ncbi.nlm.nih.gov/articles/PMC13340449/)). One trial; usable as a labelled scenario.
- No dynamic model predicts arm/leg/trunk change from a diet. Commercial patents use fixed shares (e.g. 30 % in the
  legs, [US 11069131](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11069131)) without published validation.
- Body shape: statistical body models change a scanned person's weight at fixed height
  ([MPI 2014](https://am.is.mpg.de/publications/sap-2014)), the same mechanism as our `person_shape.py`; they are
  weaker for very muscular and high-BMI bodies ([SHAPY](https://arxiv.org/pdf/2206.07036)).

## 4. Gut microbiome

What food does to the microbiome
- Changes within weeks. In a 17-week RCT fermented foods raised diversity and lowered inflammatory markers; high
  fibre raised carbohydrate-degrading genes without raising diversity ([Wastyk 2021, Cell](https://www.cell.com/cell/pdf/S0092-8674(21)00754-6.pdf)).
  Newer fibre trials show person-specific responses depending on the starting microbiome
  ([medRxiv 2025](https://www.medrxiv.org/content/10.1101/2025.11.20.25340625.full.pdf); [citizen-science RCT 2025](https://www.medrxiv.org/content/10.1101/2025.08.05.25332853.full.pdf)).
- Diet explains more microbiome variation than host genes; heritability estimates range widely
  ([review](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9980606/)).
- ZOE PREDICT (Nature 2025): 661 microbial species ranked "favourable" or "unfavourable" by association with diet
  and health; favourable species correlate with lower BMI; data public
  ([Nature 2025](https://www.nature.com/articles/s41586-025-09854-7)). Associations, not causes.

What the microbiome does to the body
- Calories absorbed: in a controlled-feeding crossover, a fibre-rich "microbiome enhancer" diet lost ~116 kcal/day
  more in stool than a Western diet, with more variation between people on that diet
  ([Corbin 2023, Nat Commun](https://www.researchgate.net/publication/371175352_Host-diet-gut_microbiome_interactions_influence_human_energy_balance_a_randomized_clinical_trial)).
  This is the one quantity that maps onto an energy-balance model (as an absorption term).
- Predicting who loses weight: mixed. Diet + microbiome + urine metabolites AUC 0.84-0.88 vs diet alone 0.62 in an
  older trial analysis ([PMC7674420](https://pmc.ncbi.nlm.nih.gov/articles/PMC7674420/)); a 2025-2026 fasting study's AUC
  was revised from 0.85 to 0.655 between versions ([Genome Med 2026](https://link.springer.com/article/10.1186/s13073-026-01765-0));
  PREVIEW found baseline microbiota predicted fat change ([PMC9125896](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9125896/)).
- Microbiome-personalised diets: ZOE METHOD (347 people, 18 weeks) reported -2.5 kg more weight loss than USDA
  advice, a secondary outcome that has been criticised ([Nat Med 2024](https://www.sochob.cl/web1/wp-content/uploads/2024/05/Effects-of-a-personalized-nutrition-program-on-cardiometabolic-health-a-randomized-controlled-trial.pdf);
  [critique](https://www.nutraingredients.com/Article/2024/05/10/Zoe-hails-personalized-nutrition-trial-success-results-come-under-scrutiny/)).
  The Weizmann-linked Personal Diet Study found no weight difference at 6 months (secondary, 2026 analysis); a 2026
  metformin trial found personalised and standard diets improved weight and HbA1c equally
  ([Commun Med 2026](https://www.nature.com/articles/s43856-026-02009-3)).
- Single microbes: Akkermansia trials are small and mostly non-significant for weight; a 2026 trial reported less
  regain after weight loss (1.2 vs 3.2 kg over 24 weeks), company-funded, (secondary)
  ([summary](https://www.sterlingmedicalcenter.org/weight-loss/akkermansia-and-prebiotic-research-2026-what-the-published-evidence-actually-shows/);
  [2025 RCT](https://www.nutraingredients.com/Article/2025/10/28/probiotic-akkermansia-may-help-manage-weight-and-slim-waists-says-rct/)).
  Not verified against the primary paper.
- Mechanistic models: genome-scale reconstructions of 7,302 (AGORA2) and 247,092 (APOLLO) gut microbes combine with
  sex-specific whole-body human models ([Nat Biotechnol 2022](https://www.nature.com/articles/s41587-022-01628-0);
  [Cell Syst 2025](https://www.cell.com/cell-systems/fulltext/S2405-4712(25)00029-8)); used for disease metabolites
  ([Alzheimer's 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC13625723/)), on a generic Western diet, not for body
  composition. Reviews: [Proc Nutr Soc 2026](https://www.cambridge.org/core/journals/proceedings-of-the-nutrition-society/article/wholebody-metabolic-modelling-and-its-prospects-in-precision-nutrition/DCEBB09123BD1AE96295043798B30D32),
  [PNAS 2026 (LLM-built human models)](https://www.pnas.org/doi/10.1073/pnas.2516511123). Industry: MetaboTwin
  (Herbalife, Wageningen, Eindhoven; to 2029; [announcement](https://www.herbalife.com/en-gb/about-herbalife/press-room/press-releases/herbalife-develops-ai-metabolic-response-model)).

## 5. Genetics

- BMI polygenic score did not change weight loss on a diet in an RCT of people at the genetic extremes
  ([Nat Commun 2026](https://www.nature.com/articles/s41467-026-75224-0)); in lifestyle programmes higher scores lost
  0.55 kg/SD more in year one but regained more ([Nat Med 2025](https://www.nature.com/articles/s41591-025-03827-z)).
- DIETFITS: a genotype pattern did not predict low-fat vs low-carb success
  ([summary](https://examine.com/articles/low-fat-vs-low-carb-for-weight-loss/)); a 2025 APOA2 reanalysis found an
  interaction only at 12 months ([USDA](https://www.ars.usda.gov/research/publications/publication/?seqNo115=419365)).
- Fat distribution: polygenic scores explain ~3 % of waist-hip-ratio variance (Lifelines,
  [medRxiv 2025](https://www.medrxiv.org/content/10.1101/2025.09.22.25336364v1.full.pdf)); a higher WHR score went with
  slightly less weight loss on meal replacement ([PMC9695448](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9695448/)).
  No trial shows genes predict where fat is lost. Review: [PMC12987140](https://pmc.ncbi.nlm.nih.gov/articles/PMC12987140/).
- The person's own DXA or tape measures their actual distribution, which is what genes would only estimate.

## What this means for the animation

Feasible now (Tier B/C, labelled): Hall model for fat and fat-free mass over weeks -> regional split from the
person's own DXA/tape ratios plus the visceral allometric rule and sex -> new mass into `person_shape.py` and HIT ->
the body and fat map at week N on the same training video. Inputs: diet energy and protein, training, optional
weight log (Kalman correction). Microbiome: an absorption range (about +-100 kcal/day) shown as uncertainty.
Genetics: not a diet-response input. Diet-type scenarios (e.g. DIRECT-PLUS visceral effect) only as labelled
"one trial" options. A pre-registered check would compare predicted vs measured DXA change in a person who logs
weight and intake (the owner's planned DXA scans).

## 6. Food types, sleep and recovery (added 2026-12-07)

Food types (what is eaten, beyond calories)
- Ultra-processed vs unprocessed, eating freely: +508 kcal/day on the ultra-processed diet, from carbohydrate and
  fat, not protein ([Hall 2019, Cell Metab](https://www.cell.com/cell-metabolism/pdf/S1550-4131(19)30248-7.pdf)). Eating rate
  alone changed intake by 369 kcal/day across diets that were both ~95 % ultra-processed
  ([AJCN 2025](https://pubmed.ncbi.nlm.nih.gov/41314613/)); free-living UPDATE trial 327 kcal/day (secondary). These are
  effects on how much people choose to eat, so they apply only when intake is not fixed.
- Fibre: ~116 kcal/day more lost in stool on a high-fibre diet (section 4).
- Diet pattern and visceral or liver fat: DIRECT-PLUS (section 3).

Sleep -> body
- Intake: partial sleep deprivation +385 kcal/day (meta-analysis, cited in a later trial; not read); sleep extension
  in short sleepers -270 kcal/day, about -162 kcal/day per extra hour ([Tasali 2022, JAMA Intern Med](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8822469/)).
- Composition of loss: with the same calorie deficit, short sleep shifts loss from fat to lean. Nedeltcheva 2010:
  56 % of loss as fat with 8.5 h vs 25 % with 5.5 h (secondary); 8-week trial: same total loss, smaller fat share with
  sleep restriction ([Sleep 2018](https://academic.oup.com/sleep/article-abstract/41/5/zsy027/4846324)). Small trials; no 2024-2026 replication found.
- Muscle building: one night without sleep cut post-meal muscle protein synthesis 18 %, cortisol +21 %, testosterone
  -24 % ([Lamon 2021](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7785053/)). Acute only; no trial measured weeks of muscle gain.

Food and drink -> sleep
- Caffeine: -45 min total sleep, -7 % efficiency, -11 min deep sleep; a 107 mg coffee at least 8.8 h before bed avoids
  the loss of sleep time ([Gardiner 2023, Sleep Med Rev](https://pubmed.ncbi.nlm.nih.gov/36870101/)).
- Alcohol: REM sleep falls with dose from about 2 standard drinks (0.5 g/kg); total sleep effects uncertain
  ([Gardiner 2025, Sleep Med Rev](https://research.monash.edu/en/publications/the-effect-of-alcohol-on-subsequent-sleep-in-healthy-adults-a-sys/)).
- Diet quality and Mediterranean diet go with better sleep, observationally only
  ([Brain Behav 2025](https://pubmed.ncbi.nlm.nih.gov/40635363/); [Mediterranean review](https://www.researchgate.net/publication/388810831_Sleep_and_the_Mediterranean_diet_A_systematic_review_and_meta-analysis));
  supplements did not reduce PSQI overall ([Nutrients 2025](https://pubmed.ncbi.nlm.nih.gov/41470897/)).

Recovery
- Strength after hard resistance or eccentric exercise is lowest at 24-72 h; trained people back near baseline by
  day 3, untrained still ~40 % down ([time-course study](https://researchportal.northumbria.ac.uk/en/publications/time-course-of-strength-and-echo-intensity-recovery-after-resista/);
  [sprint meta-analysis](https://www.researchgate.net/publication/377840434_Acute_effects_of_exercise-induced_muscle_damage_on_sprint_and_change_of_direction_performance_A_systematic_review_and_metaanalysis)).
  Protein around training: small-to-medium benefit for soreness at 24-96 h ([Eur J Clin Nutr 2022](https://www.nature.com/articles/s41430-022-01250-y)).
- Fitness-fatigue (Banister) models are still the basis of training-load tools, but their parameters are poorly
  identifiable and the fatigue term adds little prediction ([arXiv 2025](https://arxiv.org/abs/2505.20859);
  [swimmers](https://www.researchgate.net/publication/368542079_Validity_and_Accuracy_of_Impulse-Response_Models_for_Modeling_and_Predicting_Training_Effects_on_Performance_of_Swimmers);
  [3-D variant 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12880663/)). A recovery state is therefore an
  assumption to be calibrated on the person (e.g. by sensor-sole or video strength/jump checks), not a validated prediction.

## 7. Simulator design (prototype)

Daily steps, two modes: `fixed` (the plan states what is eaten; behaviour effects off) and `free` (behaviour effects on
intake: sleep, ultra-processed share).
- Energy: Hall 2011 adult model (fat F, fat-free L; Forbes partition; adaptive thermogenesis with a 14-day lag).
  Absorbed energy = intake minus a fibre term (Corbin).
- Partition modifiers: short sleep lowers the fat share of a loss (Nedeltcheva, Wang); resistance training plus
  protein adds fat-free mass at average rates (Morton), cut by large deficits (~500 kcal/day abolishes gains) and by
  short sleep (Lamon, as an assumption).
- Sleep: planned hours, reduced by caffeine near bedtime (Gardiner 2023); alcohol lowers a REM/quality score (Gardiner 2025).
- Recovery: per muscle group, fatigue from each session decays exponentially (trained faster than untrained); short
  sleep slows it (assumption). Shown as a readiness value per group, which the animation can colour.
- Uncertainty: every effect has a range; Monte Carlo gives median and 10-90 % band.
- Every effect is listed with its source and evidence grade in the output, so the display can label it.

Built (2026-12-07): `pipeline/rehabtwin/lifestyle_sim.py` (`python -m rehabtwin.lifestyle_sim plan.json --out r.json`,
`--example` for a built-in plan), tests in `pipeline/tests/test_lifestyle_sim.py` (Hall's 10 kcal/day ~ 1 lb rule,
direction of each modifier), chart `validation/runs/tissue_hit/animate/plot_lifestyle.py`. Two additions found while
testing: resistance training spares lean tissue in a deficit (Nutrients 2018 meta-analysis,
[PMC5946208](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5946208/); >= 10 weekly sets per group gave low-to-no lean loss,
[Roth 2022](https://link.springer.com/article/10.1007/s00421-022-04896-5)), and the person's true maintenance energy is
the largest uncertainty (equations within +-10 % for most adults), now sampled at +-15 %; a weight log would narrow it.
Not yet connected to the animation.

Model change (2026-12-07), after the first pre-registered fresh runs: glycogen with its water (Hall 2011 appendix)
and protein outside training (average requirement 0.66 g/kg, WHO/FAO/UNU 2007; Krieger 2006 for deficits). Study
testing ground results and the planted-defect suite: `plan/nodes/study-testing-ground-published-studies-simulated-on.md`.
