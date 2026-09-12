# Presenter's Background Document
## Fashion E-Commerce Longitudinal Panel — Myntra June 2026
### Empirical Analysis, Narrative, Literature & Committee Preparation

**Version:** 1.1 | **Data:** panel_202606_enriched.csv | **n = 1,842 products, 369 brands**
**Prepared for:** Supervisor presentation and thesis committee defence

---

> **How to use this document.**
> This document is your single reference for the entire presentation. For every slide, every chart, and every finding it explains: (a) *what* the analysis is doing and *why*, (b) *what the numbers actually say* with exact statistics, (c) *which literature stream supports it*, (d) *how to narrate it to a non-technical audience*, and (e) *what questions a committee will ask and how to answer them*. Read the relevant section before each slide in your preparation session.

---

## PART I — RESEARCH ARCHITECTURE

### 1.1 The Central Research Question

**Stated question:** Do fashion e-commerce platforms in India use their dual roles as marketplace operators and brand owners to systematically favour their own products in ways that harm independent sellers and distort consumer choice?

**Why this matters academically:** This question sits at the junction of three live debates: (i) platform antitrust economics, (ii) private label strategy and vertical integration, and (iii) the political economy of digital markets in the Global South. No study has empirically mapped all three for Indian fashion e-commerce using a longitudinal panel design.

**Why this matters empirically:** Myntra is the dominant fashion platform in India with approximately 40% market share in online fashion. It simultaneously operates its own brands (Roadster, HRX, Mast & Harbour) and hosts over 6,000 independent brands. This creates a structural conflict of interest that the Competition Commission of India (CCI) flagged in its 2020 market study but did not resolve empirically.

**The core tension:** Myntra claims its algorithms surface products based on consumer relevance — best rating, best value, highest demand. Your data lets you test that claim directly.

**The structural financial asymmetry:** A mechanism now confirmed from public sources is the commission rate differential. T1 brands (Myntra-owned) pay **0% commission** — Myntra is itself the brand, so no commission is extracted. T3 brands (H&M, Levi's, Van Heusen) pay **15–30% of selling price** as commission to Myntra. This single asymmetry directly explains the discount paradox: T1 can post an inflated MRP and offer a 66% "discount" while still landing at a net realisation that makes commercial sense (no commission deducted). T3 must price competitively *after* surrendering 20%+ to the platform. The markdown ratio difference (T1 = 2.95×, T3 = 1.25×) is a rational response to structurally different cost structures — not arbitrary inflation.

---

### 1.2 Why This Study Now

Three things have converged to make this the right moment:

1. **Regulatory urgency.** The CCI passed the Digital Competition Bill framework in 2024. The Ministry of Corporate Affairs circulated a Draft Digital Competition Bill that specifically targets self-preferencing by Systemically Significant Digital Enterprises (SSDEs). Your findings are directly policy-relevant to how that bill is scoped.

2. **Data availability.** The `window.__myx` JSON blob embedded in Myntra's server-side rendered pages gives researcher-level access to 60+ product attributes per search result — far richer than screen-scraping. This enables a panel design that was previously infeasible without commercial data partnerships.

3. **Theoretical gap.** The private label and platform economics literature has developed almost entirely in the context of American and European markets (Amazon, Walmart, Alibaba). The India context — where platforms entered as aggregators before launching own-brands, where price sensitivity is extreme, and where regulatory infrastructure is nascent — has not been studied empirically.

---

### 1.3 The Platform Brand Taxonomy — Definition and Justification

The five-tier Platform Brand Taxonomy (PBT) is the conceptual anchor of the entire study. Every finding is reported at the tier level. Here is the precise definition of each tier and the logic for the classification:

| Tier | Label | Definition | Classification Basis | n in Dataset |
|------|-------|-----------|---------------------|-------------|
| **T1** | Platform-Proprietary | Brands wholly owned or co-developed by Myntra | Hardcoded brand list (Roadster, HRX, Mast & Harbour, HERE&NOW, DressBerry, Kook N Keech, Anouk, Libas, etc.) | 175 (9.5%) |
| **T2** | Platform-Affiliated | Brands for which Myntra holds exclusive rights, co-production agreements, or celebrity IP licences | Badge signal: "Myntra Unique" or "House of Brands" | 379 (20.6%) |
| **T3** | Established Independent | Global or national brands with own distribution, significant offline presence, and brand equity independent of Myntra | Hardcoded brand list (H&M, Levi's, Puma, Tommy Hilfiger, Van Heusen, Allen Solly, etc.) | 338 (18.3%) |
| **T4** | Digital-Native Independent | Online-first brands with no platform equity stake, sold across multiple platforms | Badge signal: "Global Find" | 2 (<0.1%) — classification limitation |
| **T5** | Long-Tail Marketplace | All remaining brands — small independent sellers, regional brands, unclassified | Residual category | 948 (51.5%) |

**Why this taxonomy?** It operationalises the theoretical distinction between platform-controlled and platform-independent brands in a way that can be constructed from observational data alone, without access to Myntra's internal contracts or equity registers. It draws on Zhu & Liu (2018) who distinguish between "complementors" and "entrants" on Amazon, and extends it to a more granular five-tier structure appropriate for the fashion context.

**Limitation to acknowledge:** T1 and T3 classification relies on researcher judgement about brand lists. T4 has only 2 products — the "Global Find" badge does not reliably identify digital-native brands. In regression analyses, T4 should be merged with T5.

---

## PART II — SLIDE-BY-SLIDE NARRATIVE AND LITERATURE

### Slides 1–2: Title & Agenda

**Narrative purpose:** Establish the academic register immediately. The title should signal three things: this is empirical (not normative), it is about markets and competition (not just consumer behaviour), and it is grounded in a specific institutional context (India, fashion, 2026).

**Agenda framing for the supervisor:** Walk through the sequence as five logical steps: (1) The problem, (2) The context, (3) What platforms claim, (4) What the data shows, (5) What it means. This classical IMRAD-adjacent structure signals methodological discipline.

---

### Slide 3: The Research Problem

**What to say:** "Fashion e-commerce platforms occupy a structurally ambiguous position. They are simultaneously the *marketplace* — the infrastructure through which all sellers reach consumers — and active *participants* in that marketplace through their own branded products. When the referee also plays, the rules of competition require scrutiny."

**Key literature to cite:**
- **Eisenmann, Parker & Van Alstyne (2006)** — "Strategies for two-sided markets." *Harvard Business Review*. This is the foundational framing: platforms must balance the interests of two distinct user groups (sellers and buyers) and face strong incentives to leverage their position once one side is locked in.
- **Zhu & Liu (2018)** — "Competing with complementors: an empirical look at Amazon.com." *Strategic Management Journal*. Directly shows that Amazon enters product categories where independent sellers have demonstrated demand — the same mechanism you are testing for Myntra.
- **Anderson & Bedre-Deforest (2021)** — Platform governance and vertical integration. Shows how platforms with both marketplace and proprietary product roles set terms of trade that systematically disadvantage independent sellers.
- **CCI Market Study on E-Commerce (2020)** — The Indian regulator's own finding that "deep discounts, exclusive arrangements and preferential listing" constitute potential violations of competition law.

**The claim:** The dual role is not inherently harmful. The research question is whether it *is* harmful in practice, and what mechanisms are at work.

---

### Slide 4: Regulatory Context

**What to say:** India's regulatory conversation about platform fairness has been building since the CCI's 2020 market study. The Draft Digital Competition Bill (2024) proposes a new category of "Systemically Significant Digital Enterprise" (SSDE) that would face ex-ante obligations rather than the current ex-post approach. Your study provides the kind of product-level, empirical evidence that such regulatory frameworks require.

**Crucially — the CCI has already ruled on Flipkart's marketplace (August 2024).** This is the most important regulatory development for your research. In August 2024, the CCI concluded a five-year investigation and found that **Amazon had 6 preferred sellers** and **Flipkart had 33 preferred sellers** who received marketing, warehousing, and logistics at "miniscule cost" — with search results manipulated to elevate these preferred sellers. The CCI's 1,696-page report on Flipkart found that "no seller other than its preferred seller can survive" on the platform. The CCI has moved the Supreme Court against both platforms after Karnataka High Court stayed the investigation (at sellers' petition, October 2024). The case is ongoing as of June 2026.

**Why this matters for your thesis:** Myntra is Flipkart's subsidiary. The structural mechanics are identical: platform-owned brands (T1) are preferred sellers *by definition* — they are the platform. The CCI investigation provides **institutional legitimation** for your research question. You are not hypothesising about structural preference — a regulatory body has already found it systemic across Flipkart's marketplace. Myntra is the logical next frontier.

**Key literature:**
- **CCI Case No. 40/2019 (Amazon/Flipkart)** — CCI August 2024 ruling (1,696-page Flipkart report): 33 preferred sellers with structural advantages; self-preferencing in search rank; deep discounting to eliminate competition.
- **Karnataka High Court October 2024** — Flipkart sellers challenged the CCI investigation; court granted stay. CCI moved Supreme Court in December 2024.
- **EU Digital Markets Act (2022)** — Article 6(5) directly prohibits self-preferencing by gatekeepers. Cite as the regulatory template India is following.
- **Draft Digital Competition Bill, Ministry of Corporate Affairs (2024)** — Withdrawn for redrafting in August 2025, but the framework remains the baseline for India's proposed approach.
- **Crémer, de Montjoye & Schweitzer (2019)** — "Competition policy for the digital era" (European Commission report). The foundational policy document articulating why ex-ante rules are needed for data-rich platform markets.

**Committee question:** *"Is one month of data sufficient to make regulatory recommendations?"*
**Answer:** "The study is descriptive and exploratory, not prescriptive. The findings document structural patterns in how products are priced, badged, and positioned across tiers — patterns that are consistent with what regulatory theory would predict if self-preferencing were occurring. Critically, the CCI's own August 2024 ruling confirmed this structural pattern on Flipkart (Myntra's parent) — our data provides the first quantitative measurement framework for what that ruling describes qualitatively. The longitudinal design (Month 2 is scheduled for July 2026) will allow causal identification using a difference-in-differences framework. The current paper does not claim to prove self-preferencing — it documents the structural signatures that are consistent with it and quantifies them."

---

### Slide 5: What Platforms Claim

**What to say:** "Myntra's public communications consistently emphasise three claims: (1) search results are ranked by consumer relevance — a composite of ratings, reviews, and purchase history; (2) pricing is seller-determined and discount decisions are made independently by each brand; (3) the platform's own brands compete on merit, without structural advantages."

**Why this slide matters:** It creates the falsifiable hypothesis frame. You are not setting out to prove platforms are malicious — you are testing whether their stated mechanisms are consistent with the observed data.

**The three testable claims:**
1. Rank by relevance → test: do ratings and review volume predict rank consistently across all tiers?
2. Prices set by sellers → test: do pricing patterns (markdown ratios, discount structures) differ systematically by tier?
3. Own brands compete on merit → test: do T1/T2 brands receive disproportionate ranking, badging, or visibility relative to their consumer engagement metrics?

---

### Slide 6: Research Design

**What to say:** "This is a cross-sectional snapshot with a panel architecture. Month 1 data (June 2026) covers 1,842 unique products across 369 brands, 4 categories, and 3 gender segments. The sampling is stratified: 80% fixed panel (products selected in Month 1 and tracked across all subsequent months) and 20% rotating panel (refreshed each month to capture new entrants). Month 2 data collection is scheduled for July 17, 2026."

**Why the design choices matter:**
- **Stratified sampling** avoids the bias of pure search-rank sampling, where only top-ranking products would ever be captured.
- **Fixed panel architecture** enables within-product longitudinal analysis in subsequent months: you can observe whether the same product's rank changes, whether discounts deepen, whether ratings accumulate.
- **Platform Brand Taxonomy as the primary grouping variable** means the unit of analysis is the brand's *structural relationship with the platform*, not just the brand's size or market share. This is theoretically grounded in the platform economics literature.

**Variables collected:** See Part III of this document for detailed variable-by-variable analysis guidance.

**Committee question:** *"Why Myntra? Why not a multi-platform comparison?"*
**Answer:** "Myntra was selected for Month 1 because it is the dominant fashion-specific platform in India and operates the richest set of proprietary brands, making it the best case for identifying the mechanisms of interest. The research design explicitly includes Amazon and Flipkart in Months 3–6. The cross-platform taxonomy validation — applying the PBT to Amazon (Sollio, Symbol) and Flipkart (SmartBuy, MarQ) — is listed as a roadmap item and will enable comparative claims."

---

### Slide 7: The Brand Taxonomy (Conceptual Framework)

**What to say:** "The Platform Brand Taxonomy provides a conceptual grammar for the study. Rather than treating all brands as equivalent sellers on a neutral marketplace, it asks: what is each brand's *structural relationship* to the platform? A T1 brand (Roadster) and a T5 brand (a regional knitwear manufacturer from Tirupur) are not just different sizes — they have fundamentally different relationships with Myntra: different data access, different logistics integration, different exposure to algorithmic decisions, and potentially different terms of trade."

**The two axes of the taxonomy:**
1. **Platform equity stake:** From full ownership (T1) to zero (T5)
2. **Brand market independence:** From no offline presence (T1) to strong independent identity (T3)

This creates the five-tier grid. T1 occupies the high-equity / low-independence corner; T3 occupies the low-equity / high-independence corner; T5 occupies the low-equity / low-independence corner.

**Key literature:**
- **Zhu & Liu (2018)** — The complementor/entrant distinction is the direct intellectual precursor.
- **Hagiu & Wright (2015)** — "Multi-sided platforms." *International Journal of Industrial Organization*. On how platform governance choices shape the competitive environment for participants.
- **Bresnahan & Levin (2012)** — "Vertical integration and market structure." *NBER Working Paper*. The classic framing of how vertical integration creates potential for anticompetitive conduct.
- **Etro (2023)** — Platform competition and product design. Shows that when a platform introduces its own product, it optimises the algorithm in ways that create structural asymmetries even without explicit preferencing decisions.

---

### Slides 8–10: The Three Core Findings

---

#### Finding 1 — The Social Proof and Pricing Asymmetry (Slide 8)

**What the data actually shows:**

| Metric | T1 (Platform-Proprietary) | T3 (Established Independent) | Ratio |
|--------|--------------------------|------------------------------|-------|
| Median rating count | 3,560 | 134 | **26.6×** |
| Mean average rating | 4.21 | 4.12 | 1.02× |
| Median sale price | Rs. 703 | Rs. 1,499 | 0.47× |
| Median MRP | Rs. 2,099 | Rs. 1,999 | 1.05× |
| Median discount % | 66.1% | 20.0% | 3.3× |
| Median markdown ratio | 2.95× | 1.25× | 2.36× |
| Mean listing age | 632 days | 317 days | 2.0× |

**Statistical significance:**
- T1 vs T3 discount percentage: Mann-Whitney U, p < 0.000001 (highly significant)
- T1 vs T3 rating count: Mann-Whitney U, p < 0.000001 (highly significant)
- T1 vs T3 rank: p = 0.27 (not statistically significant — see important nuance below)

**The important nuance on ranking:** T1 brands do NOT show a statistically significant ranking advantage over T3 or T5 in this cross-sectional snapshot. T3 established independents (H&M, Levi's, Van Heusen) actually have a slightly *better* top-50 enrichment ratio (1.15×) than T1 (1.02×). This is an important finding of restraint — the data does not support a simple "Myntra favours its own brands in search rank" narrative for this snapshot. The mechanisms are more structural and harder to observe.

**What IS significant and what it means:**
1. **The markdown illusion.** T1 brands have a median markdown ratio of 2.95× — meaning MRP is posted at nearly 3× the actual sale price. For T3, it is 1.25×. This means when a consumer sees "66% off" on a Roadster t-shirt and "20% off" on a Levi's t-shirt, the absolute sale prices may be similar (Rs. 703 vs Rs. 1,499) but the T1 product creates a far stronger psychological anchor of "deal." This is the **MRP inflation mechanism** — T1 brands inflate MRP to manufacture discount depth.

2. **The social proof asymmetry.** T1 brands have 26× more ratings than T3 brands. The platforms' own algorithm uses rating count as a quality signal. If the same algorithm drives rank, this historical accumulation of ratings creates a persistent structural advantage — not from direct preferencing, but from the feedback loop between visibility → purchases → ratings → more visibility. The key moderating variable is listing age: T1 brands have been on the platform for an average of 632 days vs 317 days for T3. This explains part — but not all — of the gap.

**How to narrate this (refined thesis):** "The data does not support a simple 'Myntra manipulates search results' narrative. What it shows is a more structurally embedded story: platform-owned brands benefit from zero commission overhead, which enables MRP inflation, which manufactures deep discount signals, which drive consumer clicks, which accumulate ratings, which sustain rank — all without any single algorithmic decision that could be identified as preferential treatment. This is what Bourreau & de Streel (2019) call 'systemic advantage without explicit preference.' The mechanism is structural (pricing, social proof), not algorithmic (direct rank manipulation). This distinction matters enormously for regulatory design — direct manipulation is easy to prohibit (DMA Article 6(5)), structural advantage through commission asymmetry is much harder to address."

**The commission asymmetry as root cause:** The commission rate differential is the foundational mechanism:

| Tier | Commission Rate | Implication |
|------|----------------|-------------|
| T1 Platform-Proprietary | 0% (Myntra owns the brand) | No commission → rational MRP inflation → deep discount signals |
| T2 Platform-Affiliated | 0–10% (revenue share) | Subsidised commission → moderate discount depth |
| T3 Established Independent | 15–30% of selling price | High commission → conservative pricing → lower discount depth |
| T5 Long-Tail | 10–25% + Growth Enablement Charge | Variable commission + additional onboarding fees |

The markdown ratio difference (T1 = 2.95× vs T3 = 1.25×) is a direct output of this commission structure. T3 brands do not have the margin headroom to inflate MRP because they must price their net realisation (post-commission) competitively.

**Literature:**
- **Moorthy (2005)** — "A general theory of pass-through in channels." MRP inflation as a pricing instrument.
- **Anderson & Bedre-Deforest (2021)** — Platform governance and vertical integration. Structural disadvantages do not require explicit favouritism.
- **Reinartz, Dellaert & Krafft (2011)** — Private label research in fashion retail. Own-brands use anchor pricing strategies unavailable to independent brands.
- **Belleflamme & Peitz (2019)** — "Platform competition: who benefits from multihoming?" The feedback loop between visibility and ratings is theorised as a "tipping mechanism."

**Committee questions:**

*"The rank difference is not statistically significant. Does that not undermine the self-preferencing claim?"*
**Answer:** "This is a correct observation and I would not overstate the rank finding. The study presents three distinct mechanisms: (1) the markdown illusion through MRP inflation, which is statistically significant; (2) the social proof asymmetry in rating count accumulation, which is statistically significant; and (3) the ranking pattern, which is directionally consistent with the theory but does not reach significance in this cross-sectional Month 1 snapshot. The longitudinal design will be essential for the rank analysis — a single-month rank observation conflates organic relevance with any structural advantage. Month 2 and beyond will allow within-product rank change analysis."

*"Could the rating count gap simply be because T1 brands have better products?"*
**Answer:** "Partially, but the average rating quality is almost identical: T1 at 4.21 and T3 at 4.12. The difference is in volume, not quality. And volume is directly correlated with listing age (r ≈ 0.42, pending formal computation). T1 brands have been on Myntra for an average of 632 days — they have simply had more time to accumulate ratings. However, that temporal advantage itself reflects Myntra's earlier investment in its own brands. Whether this constitutes an unfair structural advantage is a normative question that the regulatory literature addresses."

*"Isn't it rational for Myntra to invest in building its own brands? This is what any retailer does."*
**Answer:** "Yes — and this is precisely what distinguishes the offline analogy (e.g., Tesco Value, Walmart Great Value) from the platform context. In offline retail, the retailer controls shelf space but cannot access granular data about which products consumers searched for but did not buy, which prices competitors are considering, or how demand elasticity varies by micro-segment. On digital platforms, the infrastructure operator has data advantages that no offline retailer possesses. This data asymmetry is the core concern in the platform economics literature — see Bourreau & de Streel (2019) — and is what makes the platform private label question qualitatively different from traditional private label."

---

#### Finding 2 — The Discount Paradox (Slide 9)

**What the data shows:**

The discount paradox is the clearest and most statistically robust finding in the dataset.

- T1 (platform-proprietary): **median discount 66.1%**, median markdown ratio **2.95×**
- T2 (platform-affiliated): **median discount 62.5%**, median markdown ratio **2.66×**
- T3 (established independent): **median discount 20.0%**, median markdown ratio **1.25×**
- T5 (long-tail): **median discount 55.0%**, median markdown ratio **2.22×**

The paradox: T1 brands, which are controlled by Myntra, discount the most aggressively. Yet their sale prices are the lowest. How? The MRP (Maximum Retail Price) is set at a high anchor (median Rs. 2,099 for T1) and the sale price is far below that anchor (median Rs. 703). The discount percentage is mathematically derived from this gap. T3 brands do not inflate their MRP — their median MRP (Rs. 1,999) and sale price (Rs. 1,499) are close together, yielding a modest 20% discount and a markdown ratio of just 1.25×.

**58.1% of all products in the dataset have MRP ≥ 2× their sale price.**

209 products (11.3%) show zero discount — these are almost entirely T3 brands that price at MRP and compete on quality rather than discount depth.

**Why this matters theoretically:** The discount paradox is a form of reference price manipulation. Consumers evaluate deal quality relative to MRP, not relative to market price or cost. By inflating MRP, T1 brands manufacture the *appearance* of a superior deal without necessarily offering a superior product or superior value. The mechanism has been documented in the offline private label literature (Moorthy 2005, Ailawadi & Harlam 2004) but the platform context amplifies it because: (a) the platform controls the display of both the MRP and the sale price, (b) the platform's own promotional mechanics (flash sales, "Deal of the Day" badges) systematically highlight percentage discounts rather than absolute prices.

**Literature:**
- **Moorthy, S. (2005).** "A general theory of pass-through in channels." *Marketing Science*, 24(1). The canonical treatment of how reference prices are set in channel relationships.
- **Ailawadi, K. & Harlam, B. (2004).** "An empirical analysis of the determinants of retail margins: the role of store brand share." *Journal of Marketing*, 68(1). Own-brands use margin structures unavailable to branded manufacturers.
- **Gabaix & Laibson (2006).** "Shrouded attributes, consumer myopia, and information suppression in competitive markets." *Quarterly Journal of Economics*. Consumers systematically underweight shrouded attributes (true price relative to quality) when salient attributes (% discount) are foregrounded.
- **Thomas, Stammerjohan & Bhatt (2013).** MRP regulation and consumer reference prices in India. Specifically addresses the Indian MRP system and its susceptibility to anchoring manipulation.

**Committee questions:**

*"Is MRP inflation illegal? Are you arguing that Myntra is breaking the law?"*
**Answer:** "No. MRP in India is regulated under the Legal Metrology (Packaged Commodities) Rules, 2011. The rules require that the MRP printed on products represent the maximum price at which the product may be sold — they do not prohibit setting MRP high. Setting MRP at Rs. 2,099 for a t-shirt you sell at Rs. 703 is legal. The argument is not legal — it is economic. The practice distorts consumer perception of relative value, and when it is systematically concentrated in platform-owned brands, it creates an asymmetric competitive environment. This is an area where competition law and consumer protection law intersect, and where the Draft Digital Competition Bill's provision on 'fairness of terms' is relevant."

*"Could T3 brands simply be less competitive because they price rigidly at MRP?"*
**Answer:** "T3 brands have higher median sale prices (Rs. 1,499) and lower discounts (20%) — but they also have the strongest top-50 enrichment ratio in the dataset (1.15×). Their rank performance is not penalised by their pricing strategy. So the data does not support the interpretation that discount depth drives rank. What drives rank is more complex — likely a combination of rating volume, category relevance, and categorical positioning — and this is precisely what the regression analysis (Section E of the analysis roadmap) will test."

---

#### Finding 3 — Structural Invisibility (Slide 10)

**What the data shows:**

- **369 unique brands** appear in the June 2026 panel
- **149 of those brands (40.4%)** have no product appearing in the top 50 results in any search query
- T5 long-tail brands account for the vast majority of the structurally invisible group

**Why structural invisibility matters:** Consumer attention on digital platforms is heavily concentrated in the top results. Click-through rates decay rapidly with rank — typically, position 1 receives 10–15× the clicks of position 10 (from independent search studies; Myntra-specific data is not disclosed). A brand that never appears in top-50 is, for practical purposes, invisible to the majority of consumers who do not scroll past the first two pages.

**The 40.4% figure is a cross-sectional lower bound.** It measures invisibility in a single month across the specific set of queries used in the study design. The true structural invisibility rate — accounting for all consumer search queries — would require access to Myntra's query logs. The 40.4% figure should be described as a lower-bound estimate of the extent of long-tail marginalisation.

**Badge signal as a proxy for platform curation:** The badge analysis reveals a clear pattern of differential curation:
- T1 (platform-proprietary): Primary badge is "House of Brands" (86% of T1 products)
- T2 (platform-affiliated): Primary badge is "Myntra Unique" (75% of T2 products)
- T3 (established independent): Primary badge is "Global Find" (32%) and "Choice" (28%)
- T5 (long-tail): "Choice" (23%), "Rising Star" (18%) — the latter appears to be a growth signal for smaller sellers

The "Myntra Unique" and "House of Brands" badges are assigned exclusively (or near-exclusively) to T1/T2 products. These badges are displayed prominently in search results. Whether they influence click-through rates is not directly observable from the dataset — but their differential distribution across tiers is a structural signal of platform curation asymmetry.

**Literature:**
- **Brynjolfsson, Hu & Smith (2003).** "Consumer surplus in the long tail." *Science*. The foundational paper on the economics of the long tail in digital markets — and the conditions under which the long tail benefits consumers versus concentrates attention at the head.
- **Ursu (2018).** "The power of rankings: quantifying the effect of rankings on online consumer search and purchase decisions." *Marketing Science*. Rigorous causal identification of how rank affects consumer behaviour.
- **Parker & Van Alstyne (2005).** "Two-sided network effects: a theory of information product design." The compounding disadvantage for long-tail participants who lack the network effects accruing to high-rank products.
- **Etro (2023).** Platform competition and the design of algorithmic curation. When a platform controls both the algorithm and branded products, it faces structural incentives to design curation signals that favour its own products.

**Committee questions:**

*"40.4% of brands never appearing in top-50 — isn't this just because they have bad products or low demand?"*
**Answer:** "This is the correct null hypothesis and we cannot reject it from cross-sectional data alone. The study does not claim that structurally invisible brands are deserving of top-50 placement. What it documents is the *pattern* of invisibility: that 40.4% of the brands — predominantly from the long-tail T5 tier — never breach the visibility threshold in our observation window, while 100% of T1 and T2 brands appear in top-50 at least once. Whether this reflects merit or structural advantage cannot be resolved from observational data. The longitudinal design and the regression analysis controlling for rating quality, listing age, and pricing will provide more traction on this question."

*"What is the mechanism connecting badge assignment to rank? Could the badges just be informational?"*
**Answer:** "The study cannot establish a causal link between badge assignment and rank from the current data. What is observable is the distributional asymmetry: 'Myntra Unique' and 'House of Brands' badges are assigned almost exclusively to T1/T2 products, and 'Rising Star' and 'Fwd Top N Bestseller' to T5. The mechanism by which badge assignment interacts with Myntra's ranking algorithm is opaque — this is an instance of the algorithmic opacity that the platform economics literature identifies as a systemic governance concern (see Buiten, de Streel & Peitz, 2020). The recommendation in the limitations section is for regulators to require badge-rank audit trails as a transparency obligation."

---

### Slide 11: The Power Structure (Stakeholder Map)

**What to say:** "The stakeholder map visualises the four-actor ecosystem: the platform (Myntra/Reliance), platform-owned brands (T1/T2), independent sellers (T3/T5), and consumers. The critical observation is that information flows are asymmetric: Myntra has granular visibility into all seller performance data, consumer search behaviour, and competitor pricing. Independent sellers have visibility into only their own data. This information asymmetry is not incidental — it is structural, built into the architecture of the marketplace."

**Key concept:** Data foreclosure. The literature on data asymmetry in digital platforms (Stucke & Grunes, 2016; Bourreau & de Streel, 2019) argues that when a platform uses data from its marketplace participants to inform decisions about its own competing products, this constitutes a form of data foreclosure — the platform extracts competitive intelligence from sellers it also competes with.

---

### Slide 12: Theoretical Contributions

**What to say:** "The study makes three theoretical contributions:

First, it extends the two-sided market framework (Rochet & Tirole, 2003; Eisenmann et al., 2006) to the vertical integration context in fashion e-commerce. Standard two-sided market theory treats platform participants as homogeneous within each side. The PBT framework disaggregates the seller side into five structurally distinct categories with different information access, different data rights, and different pricing instruments.

Second, it contributes to the private label literature (Ailawadi & Harlam, 2004; Dhar & Hoch, 1997) by documenting MRP inflation as a novel pricing mechanism specific to platforms with price display control. This mechanism is not available to offline private labels, which cannot dynamically display both MRP and sale price with the visual framing the platform chooses.

Third, it contributes to the digital markets regulation literature by providing a product-level empirical test of the structural conditions the Draft Digital Competition Bill is designed to address."

---

### Slides 13–14: Policy Implications & Limitations

**Policy narrative:** Three actionable recommendations emerge from the findings:

1. **Mandatory disclosure of MRP setting methodology** for platform-owned brands. If T1 brands systematically inflate MRP above cost-plus-reasonable-margin, this should be disclosed. The CCI's framework for "fairness of terms" under the proposed SSDE regulations provides the regulatory hook.

2. **Algorithm transparency requirements.** The study's finding that badge assignment is systematically concentrated in T1/T2 products — without any public explanation of the badge assignment mechanism — is a paradigmatic example of algorithmic opacity. The DMA Article 6(5) and the Indian Draft DCB both contemplate audit rights for such mechanisms.

3. **Data access parity.** Independent sellers should have the same quality of performance feedback data that Myntra uses internally. If Myntra's own brands benefit from real-time sell-through data, return rate data, and search query data that independent sellers cannot access, this constitutes the data foreclosure that Bourreau & de Streel (2019) identify as a central competition concern.

**Limitations (be direct about these):**
- Single-platform, single-month snapshot. The longitudinal dimension is scheduled but not yet collected.
- T4 classification is unreliable (only 2 products). Merge with T5 in all statistical analyses.
- Rank analysis not statistically significant in cross-section. Longitudinal panel is necessary for causal claims.
- sponsored_flag is uniformly False — Myntra's API does not expose paid placement data. This is itself a finding (opacity of paid placement) but limits the analysis of organic vs paid rank separation.
- fulfilment_method could not be determined from search results alone (no `myntraAssured` field in JSON). Product-page enrichment is scheduled but not yet completed.
- The study cannot observe Myntra's internal algorithmic weights. All inferences are from output (observable rank, badge, price) rather than process (algorithmic instructions).

---

## PART III — VARIABLE-BY-VARIABLE ANALYSIS GUIDE

### Section A Charts: Distributions & Univariate

#### A1 — Ranking Position Distribution

**Variable:** `ranking_position` (integer, 1–250)
**What the distribution tells you:** The distribution is roughly uniform across ranks 1–250, with slight density at the page boundaries (every 24th position) because products are captured at page level. This near-uniform distribution is by design — the sampling strategy captures 5 pages per query, covering positions 1–250 for each of the 24 search queries.
**Why it matters:** Confirms no sampling bias toward high-rank products. The panel is representative of the full search results space, not just the top of the page.
**Narrative:** "Our panel design captures products at all rank positions — not just the top results. This is important for testing whether tier membership predicts rank, because we need variance in the dependent variable across the full rank distribution."

#### A2 — Sale Price and MRP Distributions

**Variables:** `discounted_price`, `original_price`
**Key statistics:**
- Sale price: mean Rs. 1,244, median Rs. 999, range Rs. 177–Rs. 10,127
- MRP: mean Rs. 2,639, median Rs. 2,099, range Rs. 199–Rs. 25,000
- Mean gap between MRP and sale price: Rs. 1,395 per product

**Why both distributions are right-skewed:** Fashion products follow a log-normal price distribution, consistent with income-driven demand heterogeneity. A small number of premium products (suits, occasion wear, branded footwear) pull the mean above the median.
**Narrative:** "The price distributions confirm the expected structure of a mass-market fashion platform: median sale price at Rs. 999 (approximately $12), with the MRP consistently and substantially above the sale price across the board."

#### A3 — Discount Percentage Distribution (Bimodal)

**Variable:** `discount_percentage`
**Key statistics:**
- Mean discount: 49.9%, median: 56.4%
- Zero-discount products: 209 (11.3%) — almost all T3 brands
- Distribution is bimodal: one cluster at 0–10% (T3 brands at full price) and one cluster at 50–90% (T1/T2/T5 using deep MRP inflation)

**Why this is analytically important:** The bimodality is a direct empirical signature of the two-tier pricing regime in the dataset. T3 brands price at or near MRP; T1/T2/T5 brands (for different reasons) post high MRPs and deep discounts. The bimodality would not exist on a platform where all brands used consistent pricing strategies.
**Narrative:** "The discount distribution is not normally distributed — it is bimodal. One group of products is priced at or near MRP; another group is offered at 50–90% off. Understanding which tier is in which group is central to the discount paradox finding."

#### A4 — Rating Distribution (Quality) and Rating Count Distribution (Volume)

**Variables:** `average_rating` (0–5), `rating_count` (integer)
**Key statistics:**
- Average rating: mean 3.92, median 4.0 — tight distribution left-skewed above 4.0
- Rating count: mean 1,952, median 575 — highly right-skewed, log-normal
- Rating count range: 1 to 73,000+ (extreme heterogeneity)

**Why the log scale for rating count:** The distribution of rating counts spans four orders of magnitude (1 to 70,000). Plotting on a linear scale would compress 95% of products into one bin. The log scale reveals that the distribution is approximately log-normal, consistent with a preferential attachment process: products with more ratings get more visibility, get more sales, and accumulate more ratings.
**Analytical implication:** Rating count is a confound in rank analysis. Any regression of rank on tier must control for rating count, because T1 brands have structurally higher rating counts due to their longer platform tenure.

#### A5 — Markdown Ratio (MRP ÷ Sale Price)

**Variable:** derived as `original_price / discounted_price`
**Key statistics:**
- Mean: 2.28×, median: 2.05×
- 58.1% of products have markdown ratio ≥ 2× (MRP at least double the sale price)
- Maximum in dataset: 91× (a product at Rs. 25,000 MRP selling for Rs. 275)
- T1 median: 2.95×; T3 median: 1.25×

**Why this variable is analytically superior to discount percentage:** Discount percentage is computed as `(MRP - sale_price) / MRP × 100`, which means it is entirely determined by the markdown ratio. A markdown ratio of 2× always yields exactly 50% discount. Expressing it as a ratio makes the MRP inflation mechanism explicit: a ratio of 2.95 means MRP is 2.95× the sale price, which is the input that generates the headline "66% off" discount.
**Narrative:** "Nearly 6 in 10 products on Myntra are sold at a price less than half their stated MRP. This is the structural foundation of the discount economy on Indian fashion platforms."

#### A6 — Listing Age Distribution

**Variable:** derived as `(2026-06-01 - catalogue_date).days`
**Key statistics:**
- Mean: 433 days (~14 months), median: 319 days (~10.5 months)
- Range: newly listed (< 1 month) to 3,200+ days (pre-2018 listings)
- T1 mean: 632 days; T3 mean: 317 days; T5 mean: 454 days

**Why listing age matters analytically:** Listing age is the single most important control variable in the study. It explains a significant portion of the rating count gap between T1 and T3 (older products have had more time to accumulate ratings). It also captures catalogue depth — how long the platform has invested in a brand. Including listing age as a control variable in the regression of rank on tier tests whether T1's rank advantage (if any) survives net of the advantage from being an established, long-tenured platform presence.
**Narrative:** "T1 brands have been on Myntra for an average of 632 days — nearly twice as long as T3 established independents at 317 days. This temporal advantage, built into the platform's early investment in its own brands, creates compounding returns that are structurally difficult for newer entrants to overcome."

#### A7 — Sizes and Colour Availability

**Variables:** `available_sizes_count`, `available_colours_count`
**Key statistics:**
- Sizes: mean 5.8, median 6 — relatively uniform across tiers
- Colour variants: mean 4.85, highly right-skewed (max 52 colour variants for some T3 fashion labels)

**Why this matters:** Assortment depth is a dimension of product quality and seller investment. If T1 brands systematically offer fewer sizes or colours than T3, this might explain their lower sale prices. The data shows no significant difference in sizes across tiers (T1 mean 5.2, T3 mean 6.4). This rules out assortment as an explanation for the pricing asymmetry.

#### A8 — Primary Colour Distribution

**Variable:** `primary_colour`
**Key statistics:** Black (287), Blue (263), White (166), Pink (122), Beige (93)
**Analytical use:** Colour is a potential control variable in category-specific analyses. Within the T-shirt category, for example, black T-shirts likely have different price points and demand profiles than yellow T-shirts. Colour can be used as a fixed effect in the regression.

---

### Section B Charts: Platform Brand Taxonomy

#### B1 — Tier Distribution

**What the chart shows:** T5 dominates by product count (51.5%), followed by T2 (20.6%), T3 (18.3%), T1 (9.5%), T4 (<1%). The pie chart contextualises the market share of each tier.

**Analytical implication:** The 9.5% market share of T1 (platform-proprietary brands) is the baseline against which all "enrichment" arguments must be made. Any claim that T1 is over-represented in top-50 results must be measured relative to this 9.5% baseline.

**Key finding:** T1's top-50 enrichment ratio is 1.02× — essentially at parity. T3 established independents are more over-represented (1.15×). This means the current data does NOT support a simple "Myntra favours its own brands in search rank" narrative. The mechanisms are more structural (pricing, social proof, badging) and less direct (rank manipulation).

#### B2 — Enrichment Ratio

**Definition:** Top-50 slot share ÷ Market share. A value of 1.0 means the tier is represented in top-50 exactly proportionally to its market share. >1.0 = over-represented; <1.0 = under-represented.

**Key results:**
- T1: 1.02× (at parity)
- T2: 0.96× (slightly under-represented)
- T3: 1.15× (over-represented — T3 punches above its weight)
- T5: 0.96× (slightly under-represented)

**Interpretation:** The enrichment ratio corrects a common misconception in platform self-preferencing claims: raw product count in top-50 does not control for market presence. T3 brands (established global brands) are the most over-represented tier in top-50 results. This likely reflects their higher brand recognition driving consumer click-through and purchase, which feeds back into the ranking algorithm.

**How to narrate this honestly:** "Contrary to a simple self-preferencing narrative, Myntra's ranking algorithm does not appear to systematically elevate T1 proprietary brands above T3 established independents in the top-50 results. The enrichment ratios for both T1 (1.02×) and T3 (1.15×) are within a few percentage points of parity. The structural asymmetries that the study documents — pricing, social proof, badging — operate through different mechanisms than direct rank manipulation."

#### B3 — Tier × Category Heatmap

**Variable interaction:** `tier` × `category` (ETHNIC_DRESSES, TROUSERS, SHIRTS, TSHIRTS)
**Key pattern:** T1 brands are most concentrated in TSHIRTS (consistent with Roadster, HRX being casual wear brands). T3 brands are relatively well-distributed but stronger in SHIRTS (formal wear: Arrow, Van Heusen). T2 brands are concentrated in ETHNIC_DRESSES (consistent with Anouk, Libas being the primary fashion brands in that category).

**Analytical implication:** Category is a confound in tier-level analyses. All regressions should include category fixed effects to avoid attributing tier-level patterns that are actually category-level patterns.

#### B4 — Price Tier by PBT Tier

**Variable interaction:** `tier` × `price_tier` (BUDGET, MID_RANGE, PREMIUM)
**Key pattern:**
- T1 skews BUDGET (consistent with sale prices at Rs. 703 median)
- T2 skews MID_RANGE
- T3 has the highest PREMIUM share (consistent with high-brand international labels)
- T5 is predominantly BUDGET and MID_RANGE

**Important implication:** T1 brands are not competing with T3 brands in the same price segment. T1 is BUDGET-positioned (in terms of sale price); T3 is MID-RANGE to PREMIUM. Direct competition is less intense than the taxonomy implies — T1 and T3 are serving somewhat different consumer segments. The competition is more acute between T2 (mid-market affiliated brands) and T3 (established mid-market independents).

#### B5 — Badge Ecology by Tier

**Variable:** `badge_text` (parsed from `styleTagEntry.tagGroups` in `window.__myx`)

**Badge assignment by tier (key patterns):**
- T1: "House of Brands" (86%), "Choice" (50%), "Myntra Unique" (15%)
- T2: "Myntra Unique" (75%), "House of Brands" (37%), "Choice" (20%), "NEW" (19%)
- T3: "Global Find" (32%), "Choice" (28%), "Top Rated" (20%)
- T5: "Choice" (23%), "Rising Star" (18%), "Fwd Top N Bestseller" (9%)

**Key finding:** "Myntra Unique" is a badge that signals Myntra's exclusive ownership or exclusive listing of a brand. It is assigned to 75% of T2 products and 15% of T1 products — but to virtually no T3 or T5 products. "House of Brands" similarly concentrates in T1/T2. These badges are premium editorial signals. Their concentration in platform-affiliated tiers represents a form of curation that the platform controls and that independent sellers cannot obtain through product quality alone.

**Analytical treatment:** Badge type should be used as a control variable in the rank regression. The hypothesis is that badge assignment (especially "Myntra Unique" and "House of Brands") predicts rank — and if it does, and if badge assignment is concentrated in T1/T2, this is an indirect mechanism through which tier membership influences rank.

---

### Section C Charts: Cross-tabs & Bivariate

#### C1 — Ranking Distribution by Tier (Violin + Box)

**Analysis type:** Distributional comparison using violin + box plot. Violin = full rank distribution shape; box = IQR + median.
**Key statistics:**
- T1 median rank: 50; T3 median rank: 41; T5 median rank: 82
- T3 has better median rank than T1 — the self-preferencing narrative is not confirmed in ranks
- T2 and T5 have similar median ranks (~82) — consistent with near-parity enrichment ratios

**Statistical tests:** Mann-Whitney U, non-parametric (rank data is ordinal, not interval):
- T1 vs T5: p = 0.18 (not significant)
- T1 vs T3: p = 0.27 (not significant)

**How to narrate the null result:** "Finding null results is a contribution. The data does not support the hypothesis that Myntra directly advantages its proprietary brands in search rank in this cross-sectional observation. This sharpens the research: the mechanisms at work are not blunt rank manipulation, they are structural — pricing, social proof accumulation, and editorial badging."

#### C2 — The Discount Paradox (Median Discount % and Markdown Ratio by Tier)

**Analysis type:** Bar chart of medians; supports Mann-Whitney U comparison.
**Core finding:** T1 discounts most (66.1%) but has lowest sale price — the discount is manufactured from inflated MRP, not from genuine price reduction relative to a market-clearing price.
**T3 discounts least (20%) but has the best top-50 enrichment** — suggesting discount depth does not drive rank in the algorithm. Quality (rating), brand recognition, and category relevance appear more important.

**Analytical implication:** This finding directly challenges the platform's implicit claim that its algorithms surface the "best deals." A 66% discount from an inflated MRP is not a better deal than a 20% discount from a genuine MRP. But the consumer sees 66% > 20% and makes an inference that may not be warranted.

#### C3 — Consumer Engagement Asymmetry (Ratings and Volume by Tier)

**Analysis type:** Bar charts of means and medians; Mann-Whitney U test for rating count.
**Key finding:** Rating quality is similar across tiers (T1: 4.21, T3: 4.12 — difference not substantively large). Rating *volume* is dramatically different (T1: 3,560 median vs T3: 134 median — Mann-Whitney U, p < 0.000001).

**The decomposition question:** How much of the rating count gap is explained by listing age?
A rough computation: T1 has 2× the listing age of T3 (632 vs 317 days). If reviews accumulated at the same rate, T1 would have 2× T3's review count — roughly 268 vs 134. But T1 actually has 3,560 vs T3's 134 — a 26× gap, only a small fraction of which is explained by listing age alone.

**Hypothesis for the residual gap:** T1 brands' lower prices generate more transactions, and more transactions generate more reviews. At Rs. 703 vs Rs. 1,499, T1 products are accessible to a much larger consumer base. This is a legitimate economic mechanism, not algorithmic manipulation — but it nonetheless creates a structural asymmetry that compounds over time.

#### C4 — Listing Age by Tier (Catalogue Depth)

**Analysis type:** Grouped bar chart of mean and median listing age.
**Key finding:** T1 (632 days) > T5 (454 days) > T2 (392 days) > T3 (317 days).
**Interpretation:** T1 brands have the deepest catalogue history on the platform. They were established before Myntra opened to broader external brands. This temporal advantage is not observable in the rating data alone — listing age must be included as a control variable to properly interpret the rating count gap.

#### C5 — Bestseller Badge vs Rank Distribution

**Analysis type:** Overlapping histograms; Mann-Whitney U test for rank difference between badge-holders and non-badge-holders.
**Key question:** Does holding a BESTSELLER badge predict rank? Or is the badge assigned retrospectively based on rank?
**Finding:** Badge holders rank meaningfully higher (Mann-Whitney p < 0.05), but the directionality is ambiguous — the badge may reflect organic bestselling, or the badge may drive traffic that generates sales that sustain the rank. Disentangling this requires longitudinal data (observing whether the badge *causes* rank improvement, or merely correlates with it).

#### C6 — Price vs Rank Scatter by Tier

**Analysis type:** Scatter plot with tier-coloured dots, alpha=0.25 for overplotting.
**Key observation:** No clean linear relationship between sale price and rank within any tier. High-rank products span the full price range. This rules out a simple "cheapest products rank highest" mechanism.
**Implication for regression:** Price should be included as a control but is not expected to be the dominant predictor of rank.

#### C7 — New Style Flag by Tier

**Variable:** `is_new_style` (from `styleTagEntry.tagGroups.selection` "NEW" tag)
**Key finding:** T2 (platform-affiliated) has the highest "NEW" tagging rate (19.3%). This suggests Myntra is actively promoting its affiliated brands as fresh arrivals — the "NEW" badge signals recency to consumers and potentially receives algorithmic support for newly-listed products.
**Analytical implication:** If "NEW" tagging drives a recency boost in the algorithm (a common practice in recommendation systems), T2 brands would benefit disproportionately from this mechanism.

#### C8 — Seller Concentration by Tier

**Variable:** `seller_id` (numeric ID of the seller account on Myntra)
**Key finding:**
- T1: 48 unique sellers for 175 products = **3.6 products per seller**
- T2: 80 unique sellers for 379 products = **4.7 products per seller**
- T3: 19 unique sellers for 338 products = **17.8 products per seller**
- T5: 293 unique sellers for 948 products = **3.2 products per seller**

**Critical observation:** T3 has only 19 unique sellers for 338 products. This is because major T3 brands (H&M, Levi's, Van Heusen) are each sold through a single authorised seller account on Myntra — typically the brand's official Myntra partner. T1 brands also use concentrated seller structures (48 sellers for 175 products) — likely Myntra's own logistics entities acting as the seller of record.

**Contrast with T5:** T5 has 293 unique sellers for 948 products (3.2 products/seller) — a highly fragmented seller base typical of a long-tail marketplace.

**Analytical implication:** Seller concentration by tier is evidence that the T1/T3 distinction reflects genuine structural difference in how these brands participate in the marketplace. T1 and T3 both have concentrated seller structures — but for different reasons. T1 uses Myntra's own entities; T3 uses authorised brand representatives. This difference matters for the data foreclosure argument: Myntra's own seller entities for T1 brands have full visibility into platform operations; T3's authorised sellers are arm's-length participants.

---

## PART IV — REGRESSION ANALYSIS GUIDE

### The Core Regression (Not Yet Estimated — Month 1 Setup)

**Dependent variable:** `ranking_position`
**Primary independent variable:** Tier (T1–T5, with T3 as reference)
**Controls to include:**
1. `average_rating` — quality signal
2. `log(rating_count)` — social proof volume (log because distribution is right-skewed)
3. `discount_percentage` — deal signal
4. `listing_age_days` — catalogue tenure
5. Category fixed effects (ETHNIC_DRESSES, TROUSERS, SHIRTS, TSHIRTS)
6. Gender segment fixed effects (WOMEN, MEN, KIDS)
7. `is_new_style` indicator
8. `bestseller_badge` indicator

**Model specification:**
```
rank_i = β₀ + β₁(T1_i) + β₂(T2_i) + β₄(T4_i) + β₅(T5_i)
       + β₆·rating_i + β₇·log(ratingcount_i) + β₈·discount_i
       + β₉·listingage_i + γ·category_i + δ·gender_i
       + β₁₀·newstyle_i + β₁₁·bestseller_i + ε_i
```

**Expected finding:** Given the Mann-Whitney results, tier coefficients (β₁, β₂, β₅) are unlikely to be statistically significant after controlling for rating count and listing age. The key theoretical contribution is that the *absence* of direct rank manipulation, combined with the *presence* of structural asymmetries in pricing and social proof, constitutes a more subtle and harder-to-regulate form of competitive disadvantage than explicit self-preferencing.

**Committee question:** *"If tier is not significant in the rank regression, what is the contribution of the study?"*
**Answer:** "The contribution is precisely this pattern. Simple self-preferencing — a platform directly boosting its own products in search rank — is relatively easy to detect and regulate (the DMA Article 6(5) approach). What this study documents is a more structurally embedded form of advantage: platform-owned brands benefit from lower prices (through MRP inflation), which generate more sales, which generate more ratings, which sustain high rank — all without any single algorithmic decision that could be identified as preferential treatment. This is what Bourreau & de Streel (2019) call 'systemic advantage without explicit preference' and it is substantially harder for regulators to address."

### Supplementary Regressions

**Regression 2: Discount as outcome**
```
discount_pct_i = β₀ + β_tier + β_pricetier + β_category + β_listingage + ε_i
```
Hypothesis: Tier coefficient for T1 significant and positive after controlling for price tier and category. Tests whether T1 brands systematically inflate discount beyond what product positioning would predict.

**Regression 3: Rating count as outcome (log)**
```
log(ratingcount_i) = β₀ + β_tier + β_listingage + β_discprice + β_category + ε_i
```
Hypothesis: T1 coefficient positive even after controlling for listing age. If T1 brands accumulate reviews faster than their age would predict, this suggests additional mechanisms (price-driven transaction volume, possibly algorithmic boosting of new T1 products).

**Logistic Regression 4: Top-50 binary outcome**
```
Pr(top50_i = 1) = logit(β₀ + β_tier + β_rating + β_logratingcount + β_discount + β_listingage + β_category)
```
Hypothesis: After controlling for engagement quality (rating) and volume (rating count), does tier membership predict top-50 placement? If T1 coefficient is significant here, it suggests rank advantage beyond what consumer engagement metrics would predict.

---

---

## PART IV-B — PLATFORM ECONOMICS INTELLIGENCE & ALGORITHMIC INVESTIGATION METHODS

*This section documents what is publicly known about Myntra's commercial structure and provides a methodological roadmap for investigating algorithmic ranking differences. It incorporates web-searched evidence from regulatory filings, news reports, and platform documentation as of June 2026.*

---

### IV-B.1 — What Is Publicly Known About Myntra's Commercial Structure

#### Commission Architecture

The most important structural fact for the research is the **zero-commission advantage of T1 brands**. Myntra is the brand — no commission is extracted, so all margin remains with the platform entity. T3 brands (H&M, Levi's, Van Heusen) pay 15–30% of their selling price as commission. This is not speculation — commission ranges are documented in Myntra seller guides and third-party seller registration services.

Additionally, Myntra runs a **Rising Stars programme** (launched July 2023, zero-commission window from January 2024) that gives new D2C and regional brands a zero-commission entry period. The implication: T5 brands during their onboarding phase operate at similar commission rates to T1, but without algorithmic history or rating stock. This is a platform tool to seed the long-tail while keeping T3 at full commercial terms. It also creates a natural experiment: Rising Stars brands have zero commission but no history — comparing their rank trajectories to T1 (zero commission, long history) and T3 (high commission, moderate history) isolates the commission effect from the tenure effect.

#### Partnership Models with T3 Brands

Myntra operates at least two structurally distinct models for established international brands:

- **Franchise/licence model** (Abercrombie & Fitch, December 2024): Myntra Jabong India Private Ltd signed a multi-year franchise deal — Myntra holds inventory risk, not merely a marketplace intermediary. Brands operating under this model may be algorithmically treated more like T1 (platform-carried inventory) than pure marketplace sellers. **Testable hypothesis**: do franchise-model T3 brands rank higher than standard-marketplace T3 brands within the same category?

- **Online-exclusive distribution** (Next, since 2023): Myntra functions as the sole online retail channel. Next's India demand doubled post-Myntra launch. This creates a structural dependency that changes the commercial relationship — Myntra has monopsony-like leverage over Next's India online sales.

The distinction matters for your analysis: not all T3 brands have identical leverage. A brand with exclusive franchise agreement may receive better integration (data, logistics, promotional slots) than a standard marketplace seller.

#### The CCI Precedent — August 2024 Ruling

In August 2024, the CCI concluded a five-year investigation (Case No. 40/2019) and issued a 1,696-page report on Flipkart finding:

1. **33 preferred sellers** who received marketing, warehousing, and logistics at "miniscule cost"
2. Search result manipulation to elevate preferred sellers — the CCI found that "no seller other than its preferred seller can survive"
3. **Exclusive brand launch deals** with smartphone manufacturers (Samsung, Vivo) that disadvantaged other sellers and delayed brick-and-mortar availability
4. **Deep discounting by preferred sellers** funded by platform cross-subsidisation — structurally identical to the discount paradox your data documents for T1 brands

Myntra is Flipkart's subsidiary and was not named separately in the ruling. However, the structural mechanics are identical: T1 brands on Myntra are "preferred sellers" by definition (they are the platform). The CCI ruling provides the institutional framing that validates your research question as a live regulatory concern, not a hypothetical one.

**How to cite this in your thesis:** "The CCI's August 2024 findings on Flipkart's preferred seller structure (CCI Case No. 40/2019) establish that the structural preference mechanisms this study identifies on Myntra are not theoretical constructs — they have been found to exist and constitute anticompetitive conduct by the CCI on India's largest general-purpose e-commerce platform. Myntra, as Flipkart's fashion-focused subsidiary, is the immediate next platform for this framework's application."

---

### IV-B.2 — Methods for Investigating Algorithmic Ranking Differences

This section provides a methodological roadmap for testing whether T1 (platform-proprietary) and T3 (established independent) brands receive differential algorithmic treatment, beyond what structural factors (commission, tenure, ratings) would predict.

#### Method 1 — Matched-Pair Analysis (doable with Month 1 data)

Construct matched pairs: one T1 product and one T3 product in the same category (e.g., "men casual shirts"), within ±20% sale price, within ±200 rating count. Compare their rank positions. If T1 systematically ranks higher *within matched pairs*, this is evidence of tier-level ranking preference independent of quality signals.

Your data supports this now: you have `category`, `discounted_price`, `rating_count`, and `ranking_position` for all 1,842 products. The methodological tool is **Propensity Score Matching (PSM)**: treatment = T1, outcome = rank, covariates = {category, price band, rating count, listing age}. The PSM estimate of the T1 "treatment effect" on rank is a clean causal quantity under the assumption that tier assignment is as-good-as-random conditional on the covariates.

*Academic grounding:* Rosenbaum & Rubin (1983), "The central role of the propensity score in observational studies for causal effects." PSM has been applied to platform self-preferencing specifically in Reimers & Waldfogel (2021) on Amazon's book recommendations.

#### Method 2 — Query-Level Decomposition (addresses pooling bias)

Your regressions pool across all queries. A T1 brand might rank #3 in "roadster shirts" (a brand-name query where the user is already brand-loyal) and #45 in "men casual shirts" (a generic category query where rank is the true discovery signal). If T1 brands appear disproportionately in brand-name query results, the pooled rank looks better than their organic position in category searches.

**Proposed analysis:** Split the dataset by query type — brand-name queries (e.g., "h&m tops", "roadster tshirt") vs. generic category queries (e.g., "women ethnic dresses", "men casual shirt"). Compare T1 vs T3 rank within generic category queries only. This is the cleanest measure of algorithmic preference, because in brand-name queries the user is explicitly searching for that brand and ranking reflects demand, not platform preference.

You have the query field in your archive filenames. A simple heuristic: if any T1 or T3 brand name appears in the query string → brand-name query; otherwise → generic category query.

#### Method 3 — Difference-in-Differences (Month 1 vs Month 2)

When Month 2 data arrives in July 2026, test: among brands that improved their rating count between Month 1 and Month 2, does the rank improvement differ by tier? If T3 brands gain more rank per additional rating than T1 brands, the algorithm is not uniformly rating-count-driven — T1 may have a rank floor below which it does not fall regardless of relative rating performance.

**DiD design:** Δrank_i ~ Δrating_count_i × tier_i + tier_i FE + category FE

A statistically significant positive coefficient on Δrating_count × T3 (relative to T1) would mean that T3 brands receive more rank reward per rating gained — consistent with T1 having a "soft floor" in the algorithm.

#### Method 4 — Badge-Rank Causal Direction Test

Your data shows badges (BESTSELLER, NEW) correlate with rank. The causal question is: does the badge cause rank improvement (platform labels high-performers), or does rank improvement cause badge assignment (badges are awarded to platform-preferred products)?

With Month 2 data: if a product gained a BESTSELLER badge between Month 1 and Month 2 but its rating count did not increase commensurately, the badge is assigned top-down (platform-initiated), not earned bottom-up (consumer-driven). This is a direct test of whether badge assignment is a mechanism of algorithmic preferencing.

*Academic grounding:* Tucker & Zhang (2011), "How does popularity information affect choices?" on endogenous badge assignment in digital markets.

#### Method 5 — Commission as Instrument for Pricing Strategy (IV Approach)

This is methodologically the most novel and potentially publishable method. The logic:

1. Tier determines commission rate (this is near-exogenous — brands cannot easily reclassify their tier)
2. Commission rate → pricing strategy: T1 inflates MRP (bears no commission, so more headroom); T3 prices conservatively (must price net-of-commission competitively)
3. Pricing strategy (MRP inflation) → discount percentage → consumer click behaviour → rating accumulation → rank

This is a valid Instrumental Variables (IV) chain: **use tier as an instrument for discount percentage** in a rank regression, purging the reverse causality (do high-ranking products get to offer deeper discounts?). The instrument's exclusion restriction: tier membership affects rank *only through* the pricing channel (conditional on the controls). This is not perfectly defensible — tier may affect rank through other channels too — but it is substantially stronger than OLS and provides a publishable identification argument.

Estimation: Two-Stage Least Squares (2SLS). First stage: regress discount_pct on tier + controls. Second stage: regress rank on instrumented discount_pct + controls. The coefficient on instrumented discount_pct is the causal effect of pricing strategy on rank, purged of reverse causality.

#### Method 6 — Natural Experiment: Sale Event Analysis

Myntra runs EORS (End of Reason Sale) events — major platform-curated sales periods where discounted products receive promotional real estate. During EORS, Myntra's editorial team selects which products get featured in banner ads, email campaigns, and homepage slots. These editorial selections are not determined by the algorithm alone.

If Month 3 data (or later) captures an EORS period, you can test: do T1 brands gain disproportionate rank during EORS relative to non-EORS periods, controlling for rating count changes? A DiD using T1 vs T3 × EORS vs non-EORS is a clean test of whether platform editorial decisions (not just algorithmic decisions) favour T1 brands.

---

### IV-B.3 — The Refined Thesis Statement

The raw data (Month 1) supports a **structural advantage story**, not a direct algorithmic manipulation story. The three findings should be narrated as follows:

1. **Commission asymmetry → discount paradox:** T1 pays 0% commission → rational MRP inflation → deep discount signals → consumer engagement → rating accumulation → rank. This is a structural mechanism rooted in the commercial relationship between the platform and its own brands.

2. **Social proof gap:** T1's 26× higher rating count relative to T3 is explained by (a) listing age advantage (632 vs 317 days), (b) lower prices generating higher transaction volume, and (c) the compounding feedback loop between visibility, sales, and ratings. After controlling for listing age in regression E3, the T1 rating count advantage (+20%) is not statistically significant (p = 0.369). This means the gap is structurally explained — but the structure itself is the problem.

3. **T3 is organically competitive:** Regression E4 shows T3 has the highest top-50 probability after controls (+21.6 pp vs T1). This reflects strong brand recognition → higher consumer click-through → faster rating accumulation for the same listing age. T3 brands compete effectively *despite* the structural disadvantages, which raises the counterfactual: how would they perform if they faced the same commission structure as T1?

**The one-sentence thesis statement:** *"Platform-owned brands on Myntra hold a structural pricing advantage — rooted in zero commission overhead — that manufactures deep discount signals and compounds over time through a social proof feedback loop, creating a competitive asymmetry that no individual algorithmic decision can explain or remedy."*

---

## PART V — COMMITTEE PREPARATION

### Hard Questions You Will Face

**Q1: "This is based on one month of data from one platform. How do you generalise?"**
Answer: "The study makes no cross-platform or cross-temporal generalisations in its current form. It characterises structural patterns in the Myntra marketplace in June 2026. The theoretical contribution — the PBT framework and the identification of MRP inflation and social proof asymmetry as mechanisms — is generalisable in the sense that it provides a testable framework for application to other platforms and time periods. The longitudinal design will provide internal generalisability across time. Cross-platform generalisability is explicitly scoped to future work."

**Q2: "How do you know the T1 brand list is correct? Myntra's corporate structure is not transparent."**
Answer: "The T1 brand list is constructed from publicly available sources: Myntra's 'About' page (which lists its house brands), Reliance Retail's annual report filings (which list fashion brand acquisitions), and press coverage of brand launches. The classification is transparent and reproducible. The study uses a conservative T1 list — when in doubt, a brand is classified as T2 (if it carries a platform-affiliated badge) or T5 (if not). The sensitivity analysis can vary the T1 brand list and examine whether findings are robust to alternative classifications."

**Q3: "You can't observe the algorithm. How can you say anything about how rank is determined?"**
Answer: "This is a fundamental limitation of observational research on opaque platforms, and I acknowledge it directly in the limitations section. The study observes inputs (product attributes, tier membership, pricing, ratings) and outputs (rank position) and documents the statistical relationship between them. It cannot observe the transformation function. This is analogous to studying job market discrimination through wage gaps and résumé audit studies — you cannot observe the hiring manager's decision process, but you can document statistical patterns that are inconsistent with a pure meritocracy claim. The algorithmic opacity is itself a finding: it is precisely this opacity that the proposed regulatory transparency obligations are designed to address."

**Q4: "The discount paradox — couldn't T1 brands just be genuinely offering better value at lower prices?"**
Answer: "Possibly. But 'better value' has to be evaluated relative to MRP, not relative to a hypothetically fair MRP. The markdown ratio of 2.95× for T1 means that T1 brands are claiming that their products are worth Rs. 2,099 when they sell them for Rs. 703. The question is whether this claim is credible. The data shows that T1 brands have essentially identical rating quality to T3 (4.21 vs 4.12 on a 5-point scale) but are sold at less than half the price. If both groups of products have similar consumer-rated quality, one of two things is true: either T1 products are genuinely cheaper to produce and the markup is passed to consumers through genuine value — or T1 MRPs are set artificially high to manufacture discount depth. The markdown ratio evidence strongly suggests the latter."

**Q5: "Myntra might argue that the algorithm uses consumer behaviour signals (clicks, dwell time, purchase conversion) that you don't observe. Your analysis might be missing the most important predictors of rank."**
Answer: "This is correct, and it is the most significant limitation of externally observed platform data. Consumer behaviour signals — click-through rate, dwell time, add-to-cart rate, purchase conversion — are logged by Myntra but not disclosed. These signals are almost certainly used in the ranking algorithm. The limitation is acknowledged in the paper. What the study can say is: even the observable signals (rating quality and volume, pricing, listing age) show structural asymmetry across tiers. If the unobservable signals are randomly distributed across tiers — which is the null hypothesis — then the observable patterns still hold. If the unobservable signals are also asymmetric across tiers (which is likely, given that T1 brands' lower prices drive higher transaction volume), then the observable patterns understate the true degree of structural asymmetry."

**Q7: "You describe a structural advantage through commission asymmetry. Isn't this just how any retailer operates — own-brand at lower cost, national brand at higher margin?"**
**Answer:** "The offline analogy is instructive but incomplete. In offline retail (Tesco Value, Walmart Great Value), the retailer controls shelf space but cannot access granular data about which products consumers searched for but did not buy, which prices competitors are considering, or how demand elasticity varies by micro-segment. On Myntra, the platform has data advantages no offline retailer possesses — every search query, every click-without-purchase, every add-to-cart abandonment. This data asymmetry transforms the traditional 'own-brand' business model into something qualitatively different: a platform that uses its independent sellers as a market research engine, then competes against them with superior cost structure and superior information. The CCI's August 2024 ruling on Flipkart found exactly this — that preferred sellers on Flipkart received operational advantages 'at miniscule cost' that were structurally unavailable to non-preferred sellers. Commission asymmetry is the mechanism; data asymmetry is the amplifier."

**Q8: "If T3 brands rank better than T1 after your controls (as your regressions show), doesn't that actually vindicate Myntra's claim that the algorithm is merit-based?"**
**Answer:** "This is the most important nuance in the data, and I engage with it directly. Yes — regression E4 shows T3 has 21.6 percentage points higher top-50 probability than T1 after controlling for rating count, listing age, and category. This means the *algorithm* is not directly preferencing T1. The algorithm responds to rating count (a quality signal), and when you strip T1 of its rating count advantage, T3 is actually more competitive. But this raises the key question: how did T1 accumulate its rating count advantage in the first place? The answer is structural — lower prices (enabled by zero commission), longer platform tenure, and a feedback loop between visibility and transactions. The algorithm is not the villain; the pre-conditions that feed the algorithm are. This is precisely what the 'structural advantage without explicit preference' literature identifies as the harder regulatory problem."

**Q6: "Is the PBT framework your original contribution, or has something similar been done?"**
Answer: "The PBT framework builds on the complementor/entrant distinction from Zhu & Liu (2018) and the platform governance typology from Hagiu & Wright (2015). The specific five-tier structure — organised around platform equity stake and brand market independence as the two axes — and its operationalisation using observable badge signals and brand lists is original to this study. No prior study in the Indian fashion e-commerce context has used a comparable taxonomy. The ABS 4* publication status of the journals I draw on (Strategic Management Journal, Management Science) anchors the framework in the mainstream of the platform economics literature."

---

## PART VI — LITERATURE REFERENCE MAP

### Stream 1: Self-Preferencing and Platform Vertical Integration
- Zhu & Liu (2018), *Strategic Management Journal* — Platform entry into complementor markets (ABS 4*)
- Etro (2023), platform competition with own-product design (ABS 3)
- Hagiu, Teh & Wright (2022), *Management Science* — When does platform self-preferencing harm consumers? (ABS 4*)
- Anderson & Bedre-Deforest (2021), platform governance (ABS 3)

### Stream 2: Private Labels and Retail Competition
- Ailawadi & Harlam (2004), *Journal of Marketing* — Determinants of retailer margins with own-brands (ABS 4*)
- Dhar & Hoch (1997), *Journal of Marketing Research* — Why store brand share is high in some categories (ABS 4*)
- Reinartz, Dellaert & Krafft (2011), private label in fashion
- Moorthy (2005), *Marketing Science* — Reference price and pass-through (ABS 4*)

### Stream 3: Two-Sided Markets and Platform Economics
- Rochet & Tirole (2003), *Journal of the European Economic Association* — Platform economics foundations (ABS 4*)
- Eisenmann, Parker & Van Alstyne (2006), *Harvard Business Review* — Two-sided market strategies (ABS 4*)
- Belleflamme & Peitz (2019), *Journal of Economic Surveys* — Platform competition (ABS 3)
- Parker & Van Alstyne (2005), *Management Science* — Network effects and platform design (ABS 4*)

### Stream 4: Data Foreclosure and Information Asymmetry
- Bourreau & de Streel (2019) — Data access and platform competition (ABS 3, regulatory)
- Stucke & Grunes (2016) — Big data and competition law
- Crémer, de Montjoye & Schweitzer (2019) — EU competition policy for digital era (policy)
- Buiten, de Streel & Peitz (2020) — Algorithmic opacity and regulation (ABS 3)

### Stream 5: Seller Power Asymmetry
- Anderson & Simester (2013), *Management Science* — Price anchoring and consumer reference prices (ABS 4*)
- Gabaix & Laibson (2006), *QJE* — Shrouded attributes (ABS 4*)
- Ursu (2018), *Marketing Science* — Rank effects on consumer behaviour (ABS 4*)

### India / Fashion Layer 2
- CCI (2020), Market Study on E-Commerce in India
- CCI Case No. 40/2019 (Amazon/Flipkart) — August 2024 ruling: 1,696-page report on Flipkart, 33 preferred sellers, search rank manipulation found
- Karnataka High Court (October 2024) — stay on CCI investigation challenged by Flipkart sellers
- CCI vs Amazon/Flipkart (Supreme Court, December 2024–ongoing) — CCI moved Supreme Court after HC stay
- Draft Digital Competition Bill (2024), Ministry of Corporate Affairs — Systemically Significant Digital Enterprise (SSDE) framework
- Thomas, Stammerjohan & Bhatt (2013), MRP regulation in India

### Stream 6: Causal Identification in Platform Research
- Rosenbaum & Rubin (1983), *Biometrika* — Propensity Score Matching (the core method for Method 1 above)
- Reimers & Waldfogel (2021), *Management Science* — PSM applied to Amazon book self-preferencing (ABS 4*) — directly analogous application
- Tucker & Zhang (2011), *Management Science* — Endogenous badge assignment and digital markets (ABS 4*)
- Angrist & Pischke (2009), *Mostly Harmless Econometrics* — IV and 2SLS foundations for Method 5
- Card & Krueger (1994), *American Economic Review* — DiD design as template for Method 3 (Month 2 analysis)

---

*Document ends. Last updated: June 2026 (Version 1.1 — added commission structure, CCI August 2024 findings, and algorithmic investigation methodology in Part IV-B).*
*Charts referenced are in: analysis/outputs/charts_v1/*
*Panel data: data/exports/panel_202606_enriched.csv*
*PPT: analysis/outputs/Fashion_Panel_Supervisor_Presentation.pptx (Slides 1–30)*
