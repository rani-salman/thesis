"""
Create Evaluation Presentation PowerPoint
"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor

# Create presentation
prs = Presentation()
prs.slide_width = Inches(10)
prs.slide_height = Inches(7.5)

def add_title_slide(prs, title, subtitle):
    """Add title slide"""
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    title_shape = slide.shapes.title
    subtitle_shape = slide.placeholders[1]
    
    title_shape.text = title
    subtitle_shape.text = subtitle
    return slide

def add_content_slide(prs, title, content_points, layout=1):
    """Add content slide with bullet points"""
    slide = prs.slides.add_slide(prs.slide_layouts[layout])
    title_shape = slide.shapes.title
    title_shape.text = title
    
    # Add content
    body_shape = slide.placeholders[1]
    tf = body_shape.text_frame
    tf.clear()
    
    for point in content_points:
        if isinstance(point, tuple):
            # (level, text) for nested bullets
            level, text = point
            p = tf.add_paragraph()
            p.text = text
            p.level = level
        else:
            p = tf.add_paragraph()
            p.text = point
            p.level = 0
    
    return slide

# Slide 1: Title
add_title_slide(
    prs,
    "Evaluating Multi-Agent vs End-to-End LLM\nfor Arabic E-commerce Negotiation",
    "A Comprehensive Comparison Study\n\nSamah Mohamad AlBast\nNovember 2025"
)

# Slide 2: Core Question
slide = add_content_slide(
    prs,
    "The Core Research Question",
    [
        "What Are We Trying to Prove?",
        "",
        "Research Question:",
        (1, "Is a modular multi-agent architecture better than"),
        (1, "end-to-end LLM fine-tuning for Arabic negotiation?"),
        "",
        "Two Systems:",
        (1, "Multi-Agent: 9 specialized agents + Florence-2"),
        (1, "End-to-End: AraGPT-2 + CNN (previous thesis)"),
        "",
        "Need: Rigorous evaluation to prove which is better"
    ]
)

# Slide 3: Evaluation Strategy
slide = add_content_slide(
    prs,
    "Our Two-Tier Evaluation Approach",
    [
        "Tier 1: Apples-to-Apples Comparison",
        (1, "Use SAME metrics as previous thesis"),
        (1, "Enable direct numerical comparison"),
        (1, "Fair baseline reproduction"),
        "",
        "Tier 2: New System-Level Metrics",
        (1, "Measure real-world effectiveness"),
        (1, "Demonstrate interpretability advantages"),
        (1, "Apply statistical rigor"),
        "",
        "Strategy: Fair comparison + comprehensive assessment"
    ]
)

# Slide 4: Baseline System
slide = add_content_slide(
    prs,
    "The Baseline: End-to-End Fine-Tuned LLM",
    [
        "Previous Thesis Approach:",
        (1, "AraGPT-2 (124M parameters) fine-tuned"),
        (1, "CNN (ResNet-50) for image features"),
        (1, "RL with composite rewards"),
        (1, "Trained on 2,000 dialogue pairs"),
        "",
        "Reported Performance:",
        (1, "BLEU-4: 0.21"),
        (1, "Human ratings: Fluency 3.55/5, Consistency 3.31/5"),
        (1, "CNN: 75% brand accuracy, 84% color accuracy"),
        "",
        "This is what we need to match or beat"
    ]
)

# Slide 5: Metric 1 - BLEU-4
slide = add_content_slide(
    prs,
    "Metric 1: BLEU-4 & Cross-Entropy Loss",
    [
        "What: Automatic text generation quality",
        (1, "BLEU-4: Word overlap similarity (0-1 scale)"),
        (1, "Cross-entropy: Model confidence (lower is better)"),
        "",
        "Why: Industry standard, enables direct comparison",
        "",
        "How:",
        (1, "Run 100 test dialogues through both systems"),
        (1, "Compare generated responses to references"),
        "",
        "Success Target: BLEU-4 ≥ 0.21 (baseline)",
        "",
        "Note: Automatic - no human annotation needed"
    ]
)

# Slide 6: Metric 2 - Human Ratings
slide = add_content_slide(
    prs,
    "Metric 2: Human Ratings (1-5 Scale)",
    [
        "What: Native Arabic speakers judge quality",
        (1, "Fluency: Is Arabic grammatically correct?"),
        (1, "Consistency: Does it match conversation context?"),
        (1, "Persuasion: How persuasive is the seller?"),
        "",
        "Why: Humans are ultimate judges; BLEU misses meaning",
        "",
        "How:",
        (1, "3-5 native Arabic speakers"),
        (1, "Rate 100 test responses from both systems"),
        (1, "Compute average ratings"),
        (1, "Check inter-annotator agreement (ICC > 0.7)"),
        "",
        "Success Target: Ratings > 3.55 with p < 0.05"
    ]
)

# Slide 7: ICC Explanation
slide = add_content_slide(
    prs,
    "Inter-Annotator Agreement (ICC)",
    [
        "What: Measures how much annotators agree",
        "",
        "Example:",
        (1, "Response A: [4, 4, 5] → ICC = 0.85 (good)"),
        (1, "Response B: [2, 4, 5] → ICC = 0.35 (poor)"),
        "",
        "Why It Matters:",
        (1, "Proves ratings aren't random or biased"),
        (1, "Academic committees expect this rigor"),
        (1, "Makes evaluation defensible"),
        "",
        "Required: ICC > 0.7 for reliability",
        "",
        "ICC = 0.9: Excellent | 0.7: Good | 0.3: Poor"
    ]
)

# Slide 8: Metric 3 - Image Understanding
slide = add_content_slide(
    prs,
    "Metric 3: Image Understanding Accuracy",
    [
        "What: Brand and color extraction from images",
        "",
        "Why: Florence-2 (ours) vs CNN (baseline)",
        (1, "Previous thesis: 75% brand, 84% color"),
        (1, "Proves multimodal improvement"),
        "",
        "How:",
        (1, "Test on 200 product images"),
        (1, "Ground-truth labels available"),
        (1, "Compare Florence-2 vs CNN accuracy"),
        "",
        "Success Target: >75% brand, >84% color",
        "",
        "Note: Component-level evaluation (already done)"
    ]
)

# Slide 9: Metric 4 - Task Success
slide = add_content_slide(
    prs,
    "Metric 4: Task Success Rate (NEW - Critical!)",
    [
        "What: End-to-end conversation success",
        (1, "Full Success: Buyer goal completely satisfied"),
        (1, "Partial: Some requirements met"),
        (1, "Failure: Wrong product or no offer"),
        "",
        "Why: MOST IMPORTANT METRIC",
        (1, "Previous thesis didn't measure this"),
        (1, "Good BLEU ≠ actually helping users"),
        (1, "Measures real-world effectiveness"),
        "",
        "How: 100 scenarios like 'Find Samsung under $500'",
        (1, "Human evaluator judges outcome"),
        "",
        "Success Target: ≥70% full success rate"
    ]
)

# Slide 10: Task Success Example
slide = add_content_slide(
    prs,
    "Task Success - Example Scenario",
    [
        "Buyer Goal: 'Samsung phone under $500 with camera'",
        "",
        "Multi-Agent System:",
        (1, "Extracts: {brand: Samsung, price: <$500}"),
        (1, "Matches: Galaxy A54 ($449, 50MP camera)"),
        (1, "Offers: 'Samsung Galaxy A54 at $449'"),
        (1, "✓ FULL SUCCESS (right brand, price, feature)"),
        "",
        "End-to-End Baseline:",
        (1, "Generates: 'Samsung Galaxy S23' ($799)"),
        (1, "✗ PARTIAL (right brand, WRONG price)"),
        "",
        "Why: Multi-agent retrieves real products from DB"
    ]
)

# Slide 11: Metric 5 - Hallucination
slide = add_content_slide(
    prs,
    "Metric 5: Hallucination Rate (NEW)",
    [
        "What: Frequency of fake product information",
        "",
        "Examples of Hallucinations:",
        (1, "'This iPhone has 128GB RAM' (impossible)"),
        (1, "Mentions non-existent products"),
        (1, "Wrong specs, wrong prices"),
        "",
        "Why: E-commerce requires accuracy and trust",
        "",
        "How:",
        (1, "Run 200 test conversations"),
        (1, "Check each response for factual errors"),
        (1, "Compare against product database"),
        "",
        "Success Target: <10% hallucination rate",
        "Multi-Agent advantage: Uses database retrieval"
    ]
)

# Slide 12: Metric 6 - Failure Analysis
slide = add_content_slide(
    prs,
    "Metric 6: Failure Mode Analysis (KEY!)",
    [
        "What: WHEN system fails, WHY did it fail?",
        "",
        "Error Categories:",
        (1, "Intent Extraction (misunderstood Arabic)"),
        (1, "Image Understanding (wrong brand from image)"),
        (1, "Product Matching (returned wrong products)"),
        (1, "Dialogue Planning (wrong action choice)"),
        (1, "Response Generation (poor Arabic)"),
        "",
        "Why: KEY ADVANTAGE of multi-agent",
        (1, "Multi-agent: Trace through each agent"),
        (1, "End-to-end: Black box, can't diagnose"),
        "",
        "Target: 90%+ failures attributable to components"
    ]
)

# Slide 13: Failure Analysis Example
slide = add_content_slide(
    prs,
    "Failure Analysis - Example",
    [
        "Failed: Buyer wants iPhone, system offers Samsung",
        "",
        "Multi-Agent Trace:",
        (1, "✓ Intent Extraction: {brand: iPhone} CORRECT"),
        (1, "✗ Product Matching: Returns Samsung ERROR!"),
        (1, "✓ Dialogue Planning: MAKE_OFFER CORRECT"),
        (1, "✓ Response Generation: Fluent Arabic CORRECT"),
        "",
        "Root Cause: Product Matching Agent bug",
        "Fix: Debug and update Product Matching Agent",
        "",
        "End-to-End: Just wrong output, can't diagnose",
        "",
        "THIS IS YOUR BIG DIFFERENTIATOR!"
    ]
)

# Slide 14: Metric 7 - Statistical Tests
slide = add_content_slide(
    prs,
    "Metric 7: Statistical Significance Testing",
    [
        "What: Prove improvements aren't random chance",
        "",
        "The Question:",
        (1, "Multi-agent: 75% success vs Baseline: 68%"),
        (1, "Is this difference real or just luck?"),
        "",
        "How:",
        (1, "Run each system 5 times (different seeds)"),
        (1, "Compute mean ± standard deviation"),
        (1, "Apply t-test → get p-value"),
        (1, "If p < 0.05 → statistically significant!"),
        (1, "Report effect size (Cohen's d)"),
        "",
        "Why: Thesis committees WILL ask 'Is it significant?'",
        "Required for rigorous research"
    ]
)

# Slide 15: Example Results Table
slide = prs.slides.add_slide(prs.slide_layouts[5])  # Blank layout
title = slide.shapes.title
title.text = "Expected Results Table (Hypothetical)"

# Add text box for table
left = Inches(0.5)
top = Inches(1.5)
width = Inches(9)
height = Inches(5)
txBox = slide.shapes.add_textbox(left, top, width, height)
tf = txBox.text_frame
tf.word_wrap = True

table_text = """Metric                Multi-Agent    Baseline      p-value    Cohen's d    Result
─────────────────────────────────────────────────────────────────────────────────────
BLEU-4                0.24 ± 0.01    0.21 ± 0.02   0.08       0.42        Not significant
Fluency (1-5)         3.82 ± 0.15    3.55 ± 0.18   0.02       0.51        ✓ Significant
Consistency (1-5)     3.65 ± 0.12    3.31 ± 0.20   0.03       0.55        ✓ Significant
Persuasion (1-5)      3.71 ± 0.18    3.27 ± 0.22   0.01       0.62        ✓ Significant
Task Success (%)      75.2 ± 2.1     68.4 ± 3.2    0.03       0.58        ✓ Significant
Hallucination (%)     4.1 ± 0.8      16.3 ± 2.5   <0.001      1.85        ✓ Highly sig
Brand Accuracy (%)    89 ± 1.2       75 ± 2.1     <0.001      2.15        ✓ Highly sig

Note: p < 0.05 = significant, Cohen's d > 0.5 = medium/large effect"""

tf.text = table_text
for paragraph in tf.paragraphs:
    paragraph.font.size = Pt(11)
    paragraph.font.name = 'Courier New'

# Slide 16: Interpreting Statistics
slide = add_content_slide(
    prs,
    "Interpreting p-values and Effect Sizes",
    [
        "p-value (Is it real?):",
        (1, "p < 0.05 → Significant (95% confident)"),
        (1, "p < 0.01 → Highly significant (99% confident)"),
        (1, "p > 0.05 → Not significant (could be chance)"),
        "",
        "Cohen's d (How big?):",
        (1, "d = 0.2 → Small effect"),
        (1, "d = 0.5 → Medium effect"),
        (1, "d = 0.8 → Large effect"),
        "",
        "Example: Task Success p=0.03, d=0.58",
        (1, "Meaning: 97% confident it's real + medium effect"),
        (1, "Both p-value AND effect size matter!")
    ]
)

# Slide 17: Timeline
slide = add_content_slide(
    prs,
    "3-Phase Evaluation Timeline",
    [
        "Phase 1: Component-Level (Weeks 1-2)",
        (1, "Image Understanding: 200 images"),
        (1, "Intent Extraction: 500 utterances"),
        (1, "Product Matching: 100 queries"),
        "",
        "Phase 2: System-Level Automated (Weeks 3-4)",
        (1, "Implement baseline, run 100 dialogues × 5"),
        (1, "Compute automated metrics"),
        (1, "Failure mode analysis, statistical tests"),
        "",
        "Phase 3: Human Evaluation (Weeks 5-6)",
        (1, "3-5 Arabic annotators"),
        (1, "Rate 100 responses, compute ICC"),
        "",
        "Total Time: 6 weeks"
    ]
)

# Slide 18: Success Criteria
slide = add_content_slide(
    prs,
    "Success Criteria for Thesis Defense",
    [
        "Quantitative Improvements:",
        (1, "✓ BLEU-4 ≥ 0.21 (match baseline)"),
        (1, "✓ Human ratings > baseline +0.3 (p < 0.05)"),
        (1, "✓ Task success ≥ 70%"),
        (1, "✓ Hallucination < 10%"),
        (1, "✓ Florence-2 > CNN accuracy"),
        "",
        "Interpretability Advantage:",
        (1, "✓ 90%+ failures attributable to components"),
        (1, "✓ Clear error categorization"),
        "",
        "Statistical Rigor:",
        (1, "✓ p < 0.05 for key metrics"),
        (1, "✓ ICC > 0.7 for human ratings")
    ]
)

# Slide 19: Why Thesis-Worthy
slide = add_content_slide(
    prs,
    "What Makes This Evaluation Rigorous?",
    [
        "1. Fair Comparison",
        (1, "Reproduce previous thesis baseline"),
        (1, "Same metrics for apples-to-apples"),
        "",
        "2. Multiple Dimensions",
        (1, "Automatic + Human + Task-level metrics"),
        "",
        "3. Statistical Rigor",
        (1, "Significance tests, effect sizes, ICC"),
        (1, "Multiple runs, confidence intervals"),
        "",
        "4. Clear Contribution",
        (1, "Performance: Matches or exceeds baseline"),
        (1, "Interpretability: Can debug failures"),
        (1, "Practical: Demonstrates real advantages")
    ]
)

# Slide 20: Summary
slide = add_content_slide(
    prs,
    "Evaluation Summary",
    [
        "The Journey:",
        (1, "Question: Is multi-agent better?"),
        (1, "Strategy: Fair comparison + new metrics"),
        (1, "7 Key Metrics: BLEU, Human ratings, Image, Task"),
        (1, "          success, Hallucinations, Failure analysis"),
        (1, "Timeline: 6 weeks, 3 phases"),
        "",
        "Expected Outcome:",
        (1, "Multi-agent matches/exceeds baseline"),
        (1, "Lower hallucinations, higher task success"),
        (1, "Unique advantage: Debuggable failures"),
        "",
        "Contribution: Rigorous evidence for practical",
        "advantages of multi-agent architectures"
    ]
)

# Slide 21: Next Steps
slide = add_content_slide(
    prs,
    "Implementation Roadmap",
    [
        "Immediate Tasks:",
        (1, "1. Create ArabicNegotiateQA benchmark"),
        (1, "   • 500 annotated utterances"),
        (1, "   • 200 product images with labels"),
        (1, "   • 100 test dialogue scenarios"),
        "",
        (1, "2. Implement end-to-end baseline"),
        (1, "3. Run Phase 1: Component evaluation"),
        (1, "4. Run Phase 2: System evaluation"),
        (1, "5. Run Phase 3: Human evaluation"),
        (1, "6. Write results chapter (Chapter 7)"),
        "",
        "Timeline: Start now, complete in 6-8 weeks"
    ]
)

# Slide 22: Questions
slide = prs.slides.add_slide(prs.slide_layouts[5])  # Blank
title = slide.shapes.title
title.text = "Questions & Discussion"

left = Inches(1)
top = Inches(2)
width = Inches(8)
height = Inches(4)
txBox = slide.shapes.add_textbox(left, top, width, height)
tf = txBox.text_frame
tf.word_wrap = True

p = tf.paragraphs[0]
p.text = "Key Takeaways:"
p.font.size = Pt(24)
p.font.bold = True

takeaways = [
    "• Clear question: Multi-agent vs End-to-end",
    "• Rigorous evaluation: 7 metrics + statistical tests",
    "• Multiple dimensions: Performance + interpretability",
    "• Fair comparison: Reproduce baseline metrics",
    "• Thesis-worthy: Evidence regardless of outcome",
    "",
    "Thank you for your attention!",
    "",
    "Contact: [Your email]"
]

for text in takeaways:
    p = tf.add_paragraph()
    p.text = text
    p.font.size = Pt(18)
    if text.startswith("•"):
        p.level = 0
    elif "Thank you" in text:
        p.font.bold = True
        p.font.size = Pt(22)

# Save presentation
output_file = "Evaluation_Presentation.pptx"
prs.save(output_file)
print(f"✓ PowerPoint presentation created: {output_file}")
print(f"✓ Total slides: {len(prs.slides)}")
print(f"\nPresentation includes:")
print("  • Title and introduction (3 slides)")
print("  • 7 metrics explained (11 slides)")
print("  • Statistical rigor (2 slides)")
print("  • Timeline and success criteria (3 slides)")
print("  • Summary and next steps (3 slides)")
