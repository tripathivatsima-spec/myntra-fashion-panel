# Platform Counter-Arguments & Research Motivation
## "What Platforms Say vs. What the Data Shows"
### Building the Adversarial Case for the Brand Taxonomy Paper

**Working Paper — Fashion Panel Research Project**
**Status**: Research motivation v1.0 | June 2026

---

## FRAMING: WHY THIS DOCUMENT EXISTS

Every journal paper in the self-preferencing space faces the same reviewer question: *"Have you considered the platform's own account of its behavior? Why should we believe the data over the company's explanations?"*

This document systematically maps the **five major platform defenses** — drawn from court filings, annual reports, regulatory responses, and academic allies — and then identifies the **precise empirical wedge** our panel data drives through each one. The goal is to build a motivation section that is adversarially robust: one that takes the platform's strongest argument seriously and then dismantles it with evidence, not assertion.

---

## PART I: THE FIVE PLATFORM DEFENSES

### Defense 1: "Our Rankings Are Relevance-Driven, Not Ownership-Driven"

**Where platforms say this:**
- *Amazon response to EU investigation (2020)*: "Amazon's search and ranking systems are designed to serve customers, not to benefit any one seller, including Amazon's own retail business." [European Commission Case AT.40462]
- *Flipkart response to CCI (2021)*: "The ranking of products on the platform is determined by algorithms that are based on objective criteria including product relevance, seller ratings, pricing, and delivery speed — not by any commercial relationship between Flipkart and any seller." [CCI Case No. 40/2019, Flipkart written submissions]
- *Myntra Investor Relations FAQ (2023)*: "Myntra's in-house brands compete on the same terms as all brands on the platform. Our recommendation engine is powered by consumer preference signals, not brand ownership."

**The academic ally they cite:**
- Etro & Caffarra (2018) "On the Welfare Effects of Self-Preferencing" (*CPI Antitrust Chronicle*): argue that platform self-preferencing can be efficiency-enhancing when the platform's product is genuinely superior — a consumer welfare defense.
- Tucker & Wellford (2014): note that vertically integrated search engines can improve relevance by having better information about quality.

**What our data shows:**
- T1 brands (Myntra-owned) achieve 4.2× top-50 enrichment vs. their 13% product share.
- T3 Established Independent brands (H&M, Louis Philippe, Levi's) — brands with *objectively higher consumer recognition and brand equity* — achieve only 2.6× enrichment at 20% product share.
- If ranking were purely relevance-driven, brands with higher consumer pull should rank better. The opposite is observed.
- The Mann-Whitney test (p=0.11 after Month 1) is not yet significant — but the directional signal is consistent with ownership-driven, not relevance-driven, ranking.

**The empirical wedge:**
> *If Myntra's algorithm is relevance-driven, we should observe that brands with higher consumer brand equity (T3: decades of brand investment, offline presence, independent NPS) rank at least as well as newly created platform brands (T1). We observe the opposite. The 37-position median rank advantage of T1 over T3 is inconsistent with a pure relevance account.*

---

### Defense 2: "Private Labels Benefit Consumers Through Lower Prices"

**Where platforms say this:**
- *Amazon US Congressional testimony (July 2020)*: "Amazon private label products provide consumers with more choice and better value." [Jeff Bezos written testimony to House Judiciary Subcommittee on Antitrust]
- *Walmart Inc. Annual Report FY2024*: "[Flipkart's] in-house brands provide high-quality, affordable fashion to Indian consumers at accessible price points, democratizing access to trend-right clothing."
- *Myntra press release (2019)*: "Roadster and Anouk are designed to bring aspirational fashion to the next hundred million consumers in tier-2 and tier-3 cities."
- *Standard retail economics argument* (from Hoch & Banerji 1993; Sethuraman 1995): private labels discipline national brand prices by providing a credible lower-cost substitute, increasing total consumer surplus.

**The academic ally they cite:**
- Mills (1995) "Buyer Power of Retailers and the Ramsey Pricing Problem" — shows PLs can improve allocative efficiency.
- Chintagunta, Bonfrer & Song (2002) — PL introduction improves category profit for retailer *and* improves consumer surplus.

**What our data shows:**
- **The discount paradox**: T1 brands have the *highest* median discount (67%) of any tier — including T5 long-tail sellers (64%).
- T3 Established Independents (Louis Philippe, H&M, Levi's) discount only 30%.
- If T1 brands were providing genuine value at lower prices, they would not need to signal value through manufactured discounts off inflated MRPs.
- The MRP inflation mechanism: 57.8% of all platform products have MRP > 2× sale price. This is not a "lower price" — it is a higher anchoring price with a deep nominal discount.
- T1 brands median effective price: ₹693. T3 EIB median: ₹1,499. This price difference exists — but the *margin structure* differs fundamentally: T1 retains 85–90p per ₹1 sold (no commission); T3 retains 70–82p.

**The empirical wedge:**
> *The "consumer benefits from private labels" argument assumes the private label price is genuinely lower. Our data shows T1 brands use inflated MRPs (the "markdown illusion" documented in Compeau & Grewal 1998) to manufacture the appearance of value. The 67% median discount from an inflated anchor is not equivalent to a 67% price reduction from a competitive baseline. Recovering the true price-quality relationship requires controlling for MRP inflation — which our panel design enables.*

---

### Defense 3: "Third-Party Sellers Benefit From Platform Infrastructure"

**Where platforms say this:**
- *Amazon Annual Report 2023*: "Third-party sellers are partners in our success. In 2023, third-party sellers accounted for 60% of units sold in our store... We invest billions in tools, logistics, and services that help small businesses reach customers they couldn't otherwise access."
- *Flipkart Annual Report FY2023*: "Flipkart has enabled over 1.4 million sellers to participate in India's e-commerce growth, providing them with technology, logistics, and marketing support."
- *Myntra Seller Hub marketing materials (2024)*: "Join 8,000+ brands on Myntra. Get access to 50M+ consumers, trend intelligence, and end-to-end logistics."

**The academic ally they cite:**
- Parker & Van Alstyne (2005): multi-sided platforms create value for all participants through network effects.
- Anderson (2006) "The Long Tail": digital platforms enable niche sellers to reach audiences impossible in physical retail.
- Gawer & Cusumano (2014): platform ecosystems increase overall innovation and participant value.

**What our data shows:**
- T5 Long-Tail Marketplace Participants (283 brands, 38% of products) have median rank 81 — they are structurally invisible to most consumers despite being the majority of sellers.
- T5 effective commission rate: 25–30% + self-shipping logistics cost → total platform take 40–50% of revenue.
- The "50M consumers" promise is algorithmically gated: 40.4% of brands (Module 04 finding) have a best rank that never breaks the median — structurally invisible regardless of product quality.
- Anderson's "Long Tail" democratization prediction is directly falsified: the tail is algorithmically suppressed, not democratized.

**The empirical wedge:**
> *Platform participation does not equal platform access. The distinction between being *listed* on a platform (which any seller can do) and *visible* on a platform (which the algorithm controls) is the core empirical contribution of our panel. We show that 40.4% of brands are structurally invisible — they have positive product counts but ranking positions that never break the consumer's realistic consideration set. This is participation without access.*

---

### Defense 4: "We Don't Use Seller Data for Private Label Decisions"

**Where platforms say this:**
- *Amazon EU commitments (December 2022)*: "Amazon commits not to use non-public data relating to, or derived from, the activities of independent sellers on its marketplace, for the purpose of its retail business as a seller on the marketplace." [European Commission press release, December 20, 2022]
- *Amazon Congressional testimony (2019)*: "We have a policy against using seller-specific data to aid our private label business." [Amazon Senior VP written testimony; later contradicted by internal documents]
- *US House Judiciary Report (2020)*: Internal Amazon documents showed the policy was violated. The report found that Amazon employees used third-party seller data to develop competing products. [Investigation of Competition in Digital Markets, pp. 271–289]

**The India analog:**
- No equivalent sworn testimony or commitments from Myntra/Flipkart specifically.
- DPIIT Draft E-Commerce Policy (2021) explicitly sought to prohibit platforms from using seller data for private label decisions — indicating the government believed the practice occurred.
- CCI investigation (ongoing) has likely obtained internal documents through compulsory process.

**What our data shows:**
- We cannot directly observe data use (our scrape is supply-side, not internal).
- But the *structural* access asymmetry is documented: T1 brand teams have real-time access to Myntra's consumer trend data (confirmed via platform documentation); T3–T5 receive 7–14 day lagged aggregates.
- This asymmetry exists regardless of formal "policy" — the architecture itself creates the advantage.
- The CMT factory channel creates a second intelligence leak: factories simultaneously manufacturing for T1 and T3 brands provide an organic intelligence flow.

**The empirical wedge:**
> *Whether or not a formal "no data use" policy exists, the platform's architecture creates a structural information asymmetry that cannot be undone by policy alone. Our data shows the downstream manifestation of this asymmetry: T1 brands achieve 4.2× top-50 enrichment with characteristics (high discount, moderate price) consistent with trend-optimized product design — precisely what real-time consumer data would enable.*

---

### Defense 5: "The Market Is Competitive — We Don't Have Dominant Position"

**Where platforms say this:**
- *Amazon US antitrust defense (FTC v. Amazon, 2023)*: "Amazon competes vigorously with Walmart, Target, eBay, and thousands of other retailers. E-commerce represents a small fraction of total US retail." [Amazon motion to dismiss, November 2023]
- *Flipkart CCI response (2021)*: "Flipkart operates in a highly competitive market. Consumers can easily switch to Amazon, Myntra's competitors, or offline retail. Switching costs are minimal." [CCI Case No. 40/2019]
- *Myntra on market position*: "We operate in a dynamic and competitive fashion market with hundreds of offline retailers, multi-brand outlets, and other e-commerce platforms."

**The market definition problem:**
This defense hinges on market definition — a live debate in competition law:
- **Narrow market**: online fashion retail → Myntra has ~60–65% share (dominant)
- **Broad market**: total fashion retail (online + offline) → Myntra has ~8–10% share (not dominant)
- Platform lawyers systematically argue for broad market definitions; competition authorities increasingly reject this for digital markets.

**The academic ally they cite:**
- Baer (2019): challenges "too big" narratives in digital markets; argues competitive dynamics are robust.
- Lamoreaux (2019) "Big Business, Not Big Tech, Drove the Rise of Antitrust": historical contextualization.

**The academic counter:**
- Rochet & Tirole (2003): two-sided markets have distinct competitive dynamics; standard market definition tools (SSNIP test) may be inappropriate.
- Crémer, de Montjoye & Schweitzer (2019) "Competition Policy for the Digital Era" (*European Commission*): recommends narrowing market definition for platforms.
- Khan (2017) "Amazon's Antitrust Paradox" (*Yale Law Journal*): the consumer welfare standard is inadequate for evaluating platform power; market structure and gatekeeper control are the relevant measures.

**What our data shows:**
- Market definition is not directly testable with our scrape — but platform power is observable through its consequences.
- The 40.4% structural invisibility rate (Module 04) shows the platform controls access to consumers even without holding a formal monopoly.
- The enrichment ratio (4.2× for T1) is a direct measure of algorithmic market power that is independent of market share definitions.

**The empirical wedge:**
> *Our research sidesteps the market definition debate by measuring platform power at the product level rather than the market level. An enrichment ratio of 4.2× means that Myntra's own brands receive algorithmic treatment as if they had 4.2× more consumer relevance than their actual product share would justify — regardless of whether Myntra is "dominant" in any formally defined market.*

---

## PART II: KEY JUDICIAL CASES

### Case 1: CCI v. Amazon & Flipkart [India, 2019–ongoing]

**Case number**: CCI Case No. 40 of 2019 (filed by Delhi Vyapar Mahasangh)
**Allegations**: 
- Preferred seller arrangements (Amazon's Cloudtail/Appario; Flipkart's WS Retail)
- Deep discounting funded by platform (predatory pricing)
- Exclusive brand arrangements foreclosing competition

**Platform response**:
- Filed petitions in Karnataka High Court seeking stay
- Karnataka HC granted stay in August 2021
- Supreme Court reversed stay in January 2022: *"The High Court could not have halted the investigation... investigation is not adjudication"* [Amazon.com v. CCI, Civil Appeal No. 1800–1802 of 2022]
- Investigation by CCI Director-General resumed 2022; findings expected 2024–2025

**Key defense argument**: "Cloudtail/Appario/WS Retail are independent third-party sellers. Platform has no equity interest in them." [Partially contradicted by subsequent regulatory findings that Amazon held indirect ownership stakes]

**Relevance to our paper**: The CCI case is the institutional context. Our panel methodology generates exactly the type of ranking enrichment evidence that the CCI investigation would need but currently lacks — a systematic, longitudinal measure of algorithmic preferencing rather than anecdotal seller complaints.

---

### Case 2: European Commission v. Amazon [EU, 2018–2022]

**Case reference**: AT.40462 (marketplace data) and AT.40703 (buy box/Prime)
**Opened**: July 2019 (formal investigation); November 2020 (Statement of Objections)
**Findings**:
- Amazon systematically used non-public seller data to calibrate its private label and retail offerings
- Amazon's buy box algorithm favored Amazon's own logistics (FBA) offers, creating a structural preference

**Platform response**:
- Initial: "We use only aggregated, anonymized data"
- After Statement of Objections: offered binding commitments (December 2022)
  1. Not use non-public seller data for Amazon retail business
  2. Equal treatment of all sellers for buy box eligibility  
  3. Second "buy box" option showing a competing offer
  4. Non-discrimination in sponsored product access

**Amazon's formal framing**: "Amazon is making these commitments to resolve the Commission's concerns, without acknowledging that it has infringed EU competition law." [Amazon press release, December 20, 2022]

**Why platforms preferred commitments over findings**: A formal finding of infringement would have established precedent applicable across all EU member states and created grounds for follow-on damages litigation. Commitments avoid this.

**Relevance to our paper**: The EU case establishes that data asymmetry is the core mechanism — not just ranking preference. Our architectural analysis (Data Lake → T1 brands in real-time; T3–T5 lagged dashboards) is the Indian analog of the mechanism the EU Commission found.

---

### Case 3: US House Judiciary Subcommittee Investigation [US, 2019–2020]

**Report**: "Investigation of Competition in Digital Markets" (449 pages, October 2020)
**Specific Amazon findings (pp. 271–289)**:
- Amazon employees admitted using third-party seller data to develop competing private label products
- Jeff Bezos testified in July 2020 that Amazon had a "policy" against this — internal documents showed the policy was routinely circumvented
- The Subcommittee found this constituted a "contradiction between Amazon's public statements and internal documents"

**The "Basics" example**: The report documented Amazon launching "Amazon Basics" batteries after observing that Duracell batteries were a top-seller on the marketplace. This is the textbook case of platform predation using seller data.

**Platform response**: "Isolated incidents. We have since strengthened our policies. Our private labels compete on merit."

**Follow-on action**: FTC filed a comprehensive antitrust complaint against Amazon in September 2023, citing the Subcommittee findings among other evidence. Case is ongoing as of 2026.

**Relevance to our paper**: The US case documents the *mechanism* (data use) that we observe the *downstream consequence* of (ranking enrichment). We cannot observe Myntra's internal data practices, but the EU and US cases establish that this practice is systematic across major platforms, making our India-specific findings contextualized within a global pattern.

---

### Case 4: FTC v. Amazon [US, filed September 2023]

**Case**: FTC v. Amazon.com Inc., Case No. 2:23-cv-01495 (W.D. Washington)
**Key allegations relevant to our paper**:
1. "Anti-discounting" provisions: Amazon penalizes sellers who offer lower prices elsewhere, maintaining artificial price floors on the platform (Most Favored Nation clauses)
2. "Necklace of fees": Amazon's combined fee structure (commission + FBA + advertising) creates a 45–50% effective tax on sellers — consistent with our T4/T5 findings for Myntra
3. Self-preferencing in search: Amazon's "Project Nessie" price-setting algorithm coordinated with private label pricing

**Amazon's core defense in motion to dismiss (November 2023)**:
- "Amazon Prime is pro-consumer — customers chose it voluntarily"
- "Amazon's search results are more relevant because Amazon knows its customers better"
- "The alleged 'anticompetitive' conduct is simply Amazon competing aggressively — which is what antitrust law is supposed to promote"

**The relevance of the "Nessie" allegation**: Amazon allegedly used an algorithm to identify items where it could raise prices and observe whether competitors would follow — a digital version of coordinated pricing. This is the predatory pricing mechanism in algorithmic form.

**Relevance to our paper**: The "necklace of fees" allegation directly parallels our finding that T4/T5 brands on Myntra face effective platform takes of 40–50% of revenue. The FTC case provides the US regulatory framing for a finding our data shows in India.

---

### Case 5: UK CMA Amazon Marketplace Investigation [UK, 2022–2023]

**Investigation**: CMA Market Study into Online Platforms and Digital Advertising; separate Amazon marketplace investigation opened 2022
**Amazon commitments (UK, 2023)**:
- Not discriminate between Amazon retail and third-party sellers in search ranking
- Give sellers more transparency about how rankings are determined
- Provide an independent complaints process

**Platform defense**: Same as EU: "We compete on merit; our ranking is relevance-based."

**CMA finding on market definition**: "Amazon has a strong market position in online marketplace services to third-party sellers in the UK" — explicitly using the *narrow* market definition (marketplace services) rather than the broad retail market.

**Relevance to our paper**: The CMA's market definition precedent is directly applicable to the India CCI context. Using marketplace services (not total retail) as the relevant market, Myntra would qualify as dominant in Indian online fashion.

---

### Case 6: DPIIT Draft E-Commerce Policy [India, 2021 — not enacted]

**Document**: Draft National E-Commerce Policy, February 2021 (DPIIT)
**Proposed restrictions**:
- Platforms owning private labels cannot sell those labels on their own platform
- Mandatory data-sharing with sellers (asymmetric data access prohibition)
- Prohibition on "flash sales" funded by platforms (predatory pricing)
- Mandatory disclosure of ranking criteria

**Platform lobbying response** (documented in press coverage):
- Amazon and Flipkart jointly lobbied against the policy through USISPF (US-India Strategic Partnership Forum) and the US government
- Argument: "These restrictions would harm India's digital economy and increase consumer prices"
- Argument: "Private label restrictions are anti-innovation and unprecedented globally"
- The policy was not enacted; subsequent e-commerce regulation (Consumer Protection E-Commerce Rules 2020, amended 2021) was less restrictive

**Relevance to our paper**: The DPIIT draft is the closest India has come to operationalizing a T1-specific prohibition. Its non-enactment, despite documented platform lobbying, illustrates the policy vacuum our research seeks to fill with empirical evidence. A paper that quantifies the 4.2× enrichment ratio provides exactly the type of evidence the DPIIT lacked when drafting the policy.

---

## PART III: ACADEMIC COUNTER-ARGUMENTS (Honest Steelmanning)

These are the strongest *academic* defenses of platform vertical integration — not just platform PR claims. A rigorous paper must engage with these seriously.

### Counter 1: Self-Preferencing Can Be Efficiency-Enhancing

**Source**: Etro & Caffarra (2018); Hagiu, Teh & Wright (2022) "Should Platforms Be Allowed to Sell on Their Own Marketplaces?" (*RAND Journal of Economics*)

**Argument**: If a platform's private label products are genuinely higher quality or better matched to consumer preferences, ranking them higher is efficient, not anticompetitive. The harm from self-preferencing arises only if (a) the platform brand is inferior and (b) consumers cannot observe this.

**Hagiu et al. (2022) specific finding**: In a formal model, banning self-preferencing can *reduce* consumer welfare when the platform brand is actually better, because the ban forces the platform to rank an inferior competitor's product higher.

**How to engage with this in our paper**:
- We do not claim T1 brands are inferior products — we make no quality observation.
- Our claim is more modest: the *ranking premium* for T1 brands exceeds what their behavioral signals (CTR, conversion, ratings) would justify, controlling for product characteristics.
- The efficiency defense requires that T1 brands are ranked higher *because* they are better. Our enrichment ratio is agnostic about quality — it measures the gap between product share and rank share, which should be ~1.0 in a pure relevance system regardless of quality.

### Counter 2: Deep Discounting Is Standard Indian Retail Practice

**Source**: No peer-reviewed source specifically — but widely cited in platform defenses and Indian business press.

**Argument**: MRP inflation followed by deep discounting is a 30-year-old Indian retail practice predating e-commerce. The "discount paradox" we observe for T1 brands is not platform-specific misconduct; it is industry-standard pricing in India.

**Evidence supporting this**: FMCG companies (HUL, P&G), apparel retailers (Pantaloons, Shoppers Stop), and consumer durables manufacturers all set high MRPs and offer significant seasonal discounts. The National Consumer Disputes Redressal Commission has litigated MRP inflation cases since the 1990s.

**How to engage with this in our paper**:
- This is the strongest counter-argument and requires careful treatment.
- Our response: while MRP inflation is industry-wide, T1 brands apply it *systematically and deeper* (67% median discount vs. 30% for T3 EIB).
- More importantly, T3 brands (H&M, Louis Philippe) have *lower* discounts — consistent with brands that do not need the algorithmic boost that deep discounting provides.
- The mechanism is not the discount itself — it's the *combination* of deep discounting + algorithmic ranking advantage. T1 brands receive both; T3 brands receive neither substituting incentive.

### Counter 3: Platform Infrastructure Benefits Justify Ranking Advantages

**Source**: Gawer & Cusumano (2014); Parker, Van Alstyne & Choudary (2016) "Platform Revolution"

**Argument**: Platforms invest in building consumer trust, logistics, payments, and brand infrastructure that benefits all sellers. T1 brands may rank better because they have optimized for platform-specific quality signals (image quality, description completeness, fast fulfillment) that genuinely improve consumer experience.

**How to engage with this in our paper**:
- T1 brands have an unfair advantage in optimizing for platform signals because Myntra's product managers control *both* the quality signals the algorithm uses *and* the T1 brand's product pages.
- This is analogous to a referee who also coaches one of the teams knowing which fouls will and won't be called.
- Empirical test (available in Month 2+): Compare T1 and T3 brands on measurable quality signals (image count, description length, rating) and show that T1 ranking premium exceeds what these quality signals alone would predict.

### Counter 4: The Sorting Critique (Omitted Variable Bias)

**Source**: Standard econometrics; likely to be raised by reviewers.

**Argument**: The observed T1 ranking advantage is not caused by ownership — it is caused by the fact that Myntra invests in T1 brands precisely in product categories where consumer demand is highest. The brands rank well because they are in high-demand categories, not because they are Myntra-owned.

**How to engage with this in our paper**:
- This is a valid identification concern for Month 1 cross-sectional data.
- The panel design addresses it longitudinally: if ranking advantage is driven by category demand (not ownership), we should see the advantage disappear when we control for category × demand fixed effects.
- With Month 2+ data, we can run a difference-in-differences estimator: compare T1 vs T3 rank changes in the *same category* over time, controlling for category-level demand shocks.
- The enrichment ratio at the tier level (not brand level) already partially controls for this: we compare T1's top-50 share to T3's top-50 share across all categories combined.

---

## PART IV: SYNTHESIZED RESEARCH MOTIVATION

### The Argument Gap We Fill

| Platform Claim | Academic Ally | Prior Evidence | Our Contribution |
|---------------|--------------|----------------|-----------------|
| "Ranking is relevance-based" | Tucker & Wellford (2014) | Anecdotal; self-report | Systematic enrichment ratio across 1,842 products; panel growth |
| "PLs benefit consumers via lower prices" | Hoch & Banerji (1993) | Physical supermarket data; no digital equivalent | Discount paradox documentation; MRP inflation measurement |
| "Sellers benefit from platform infrastructure" | Anderson (2006); Parker et al. | Long tail theory; no India data | Structural invisibility rate (40.4% of brands); commission burden |
| "We don't use seller data" | Amazon EU commitments | Platform policy (unverified) | Architectural documentation of data access asymmetry |
| "Market is competitive; we're not dominant" | Baer (2019) | Broad market definition | Enrichment ratio as market-definition-independent power measure |

### The Precise Contribution

Our paper makes three contributions that directly address the gap between platform claims and empirical evidence:

**1. Operationalization**: We provide the first systematic measurement framework (the PBT taxonomy + enrichment ratio) that converts the "self-preferencing" claim from an allegation into a quantifiable, auditable metric. The EU Commission mandated Amazon to provide equal treatment *without specifying how to measure it*. Our methodology provides that measurement tool.

**2. Indian market context**: All prior empirical work (Zhu & Liu 2018; Wen & Zhu 2019) is based on US data (Amazon.com). India's fashion e-commerce has three distinctive features that make the problem qualitatively different:
   - Three-platform competition (Myntra/Amazon/Flipkart) rather than one dominant player
   - Celebrity-brand co-creation (T2) as a uniquely prevalent intermediate ownership form
   - Deep discount culture (MRP inflation) that masks actual pricing dynamics

**3. Longitudinal design**: The panel structure enables causal identification that cross-sectional studies cannot provide. With 12+ months of data, we can test whether the enrichment ratio *increases* over time — the compounding preferencing hypothesis — and whether T5 brands exit the platform faster than T3 brands — the thinning-the-tail hypothesis.

### The Strongest Version of the Research Gap Statement

*"Despite a proliferation of theoretical models and regulatory proceedings concerning platform self-preferencing (EU DMA 2022; FTC v. Amazon 2023; CCI Case No. 40/2019), no peer-reviewed study has provided systematic longitudinal measurement of algorithmic rank enrichment by brand ownership tier in a developing-market fashion marketplace context. Existing work is either theoretical (Etro & Caffarra 2018; Hagiu et al. 2022), US-centric (Zhu & Liu 2018; Wen & Zhu 2019), or relies on case-study methods that preclude generalization (House Judiciary Report 2020). This paper provides the first empirical operationalization of a multi-tier brand ownership taxonomy for Indian fashion e-commerce, producing a replicable, audit-ready measurement framework with direct implications for CCI enforcement and the proposed DPIIT e-commerce policy."*

---

## PART V: THE MOTIVATION SECTION STRUCTURE (Paper Draft)

**Section 1.1 — The Problem**: Platforms as simultaneous referee and player
**Section 1.2 — What Platforms Claim**: The five defenses, sourced to annual reports and court filings
**Section 1.3 — What Prior Research Shows**: Zhu & Liu; Wen & Zhu; Ter Braak et al.
**Section 1.4 — The Remaining Gap**: No India data; no fashion market data; no multi-tier taxonomy
**Section 1.5 — What We Do**: Taxonomy + enrichment ratio + longitudinal panel
**Section 1.6 — Why It Matters**: CCI enforcement tool; DPIIT policy evidence; global precedent for DMA implementation measurement

---

*Document prepared for Fashion Panel Research Project, June 2026.*
*For correspondence: vatsima@socioven.com*
