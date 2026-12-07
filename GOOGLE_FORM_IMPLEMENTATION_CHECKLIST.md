# Google Form Implementation Checklist

## Setup Human Evaluation Form for 25 Conversations

This checklist walks you through creating the Google Form step-by-step in Google Forms.

---

## PHASE 1: Form Setup (10-15 minutes)

### Step 1: Create New Google Form
- [ ] Go to [forms.google.com](https://forms.google.com)
- [ ] Click **"+ Create"** (Blank form)
- [ ] Click **"Untitled form"** to rename it
- [ ] **Title**: تقييم جودة محادثات البيع الآلية (Human Evaluation of Automated Sales Conversations)
- [ ] **Description**:
```
شكراً لموافقتك على تقييم محادثات البيع الآلية.
هذا المشروع يهدف إلى تحسين نظام تفاعل العملاء.
الوقت المتوقع: 30-45 دقيقة
اللغة: العربية والإنجليزية

---

Thank you for agreeing to evaluate automated sales conversations.
This project aims to improve customer interaction systems.
Estimated time: 30-45 minutes
Language: Arabic and English
```

### Step 2: Configure Form Settings
- [ ] Click **Settings** (gear icon, top right)
- [ ] Tab: **General**
  - [ ] Uncheck "Collect email addresses" (unless you want to track who responded)
  - [ ] Check "Shuffle question order" → **NO** (keep sequential)
  - [ ] Check "Randomize question order" → **NO** (keep conversations in order)
- [ ] Tab: **Presentation**
  - [ ] Progress bar: **ON**
  - [ ] Show link to submit another response: **ON**
  - [ ] Confirmation message: Enable and add:
```
شكراً لك! تم استقبال تقييمك بنجاح.
Thank you! Your evaluation has been received successfully.
```
- [ ] Tab: **Responses**
  - [ ] Put "New responses go to:" → Select **Google Sheets** (create new)
  
### Step 3: Save Initial Form
- [ ] Press **"Save"** at top right
- [ ] Google Sheets created automatically with name like "Form responses 1"

---

## PHASE 2: Demographics Section (5 minutes)

### Step 4: Add Demographics Header
- [ ] Click **"Add item"** (+ icon below title)
- [ ] Select **Section**
- [ ] **Title**: ‏معلومات عامة / General Information
- [ ] **Description**: Please provide some information about yourself

### Step 5: Add Demographics Questions
Add 5 **Short Answer** questions in this section:

**Question 1: Name (Optional)**
```
الاسم (اختياري) / Your Name (Optional)
Question type: Short answer
Required: NO
```

**Question 2: Nationality (Required)**
```
الجنسية / Nationality
Where are you from?
Question type: Drop-down
Required: YES
Options: Saudi Arabia, UAE, Egypt, Jordan, Iraq, Syria, Yemen, Kuwait, Other (أخرى)
```

**Question 3: Native Arabic Speaker (Required)**
```
هل اللغة العربية هي لغتك الأم؟ / Is Arabic your native language?
Question type: Multiple choice
Required: YES
Options: Yes (نعم), No (لا)
```

**Question 4: Online Shopping Experience (Required)**
```
كم سنة من خبرتك في التسوق الإلكتروني؟ / Years of online shopping experience?
Question type: Multiple choice
Required: YES
Options: 
- Less than 1 year (أقل من سنة)
- 1-3 years (1-3 سنوات)
- 3-5 years (3-5 سنوات)
- More than 5 years (أكثر من 5 سنوات)
```

**Question 5: Recent Tech Purchases (Required)**
```
هل قمت بشراء منتجات تقنية (هاتف، لابتوب، إلخ) في الـ 6 أشهر الأخيرة؟ / Have you purchased tech products in the last 6 months?
Question type: Multiple choice
Required: YES
Options: Yes (نعم), No (لا)
```

---

## PHASE 3: Instructions Section (5 minutes)

### Step 6: Add Instructions Section
- [ ] Click **"Add item"** → **Section**
- [ ] **Title**: تعليمات التقييم / Evaluation Instructions
- [ ] **Description**: Copy the following exactly:

```
### معايير التقييم - Evaluation Criteria

لديك 5 معايير لتقييم كل محادثة. يرجى قراءة الشرح والأمثلة أدناه بعناية.

You have 5 criteria to evaluate each conversation. Please read the explanation and examples below carefully.

---

#### 1️⃣ الملاءمة (RELEVANCE) - هل الإجابة ملاءمة لسؤال العميل؟
Does the response directly address the customer's question or request?

❌ **سيئة / Poor example:**
(Customer asks: "هل يدعم هذا الهاتف شرائح ثنائية؟ Does this phone support dual SIM?")
(Response: "لدينا هواتف رائعة جداً" - We have great phones)
→ الإجابة لم تعنى بالسؤال مباشرة

✓ **ممتازة / Excellent example:**
(Response: "نعم، يدعم شرائح SIM مزدوجة. تستطيع استخدام شرائح من شركتين مختلفتين" - Yes, it supports dual SIM...)
→ الإجابة ملاءمة للسؤال

**Scale: 1 = Not relevant at all | 5 = Perfectly relevant**

---

#### 2️⃣ الطلاقة (FLUENCY) - هل النص العربي صحيح ومطلق؟
Is the Arabic grammatically correct and natural sounding?

❌ **سيئة / Poor example:**
"جهاز هذا معالج سريع جداً وشاشة كويسة"
→ أخطاء نحوية: "جهاز هذا" خطأ، "كويسة" عامية

✓ **ممتازة / Excellent example:**
"هذا الجهاز يتميز بمعالج سريع وشاشة عالية الدقة"
→ نحو صحيح، لغة فصحى سليمة

**Scale: 1 = Very poor Arabic | 5 = Excellent Arabic**

---

#### 3️⃣ الإقناعية (PERSUASIVENESS) - هل تحاول الإجابة إقناع العميل؟
Does the response try to convince the customer to buy? Does it highlight benefits?

❌ **سيئة / Poor example:**
"السعر 1200 دولار"
→ رد حيادي بدون إقناع

✓ **ممتازة / Excellent example:**
"السعر 1200 دولار فقط - وهو أفضل سعر في السوق لهاتف بهذه المواصفات. معالج i7 + شاشة OLED = تجربة ممتازة" 
→ يحاول الرد إقناع العميل

**Scale: 1 = Not persuasive at all | 5 = Very persuasive**

---

#### 4️⃣ التحديد (SPECIFICITY) - هل استخدمت الإجابة تفاصيل محددة؟
Does the response use specific details (names, numbers, specs) or just generalities?

❌ **سيئة / Poor example:**
"لدينا كاميرات جيدة جداً"
→ تعميم، بدون تفاصيل محددة

✓ **ممتازة / Excellent example:**
"Samsung Galaxy A12 بكاميرا 13 ميجابكسل وشاشة AMOLED بدقة 2400x1080"
→ تفاصيل محددة: النموذج والمواصفات بالأرقام

**Scale: 1 = Very generic | 5 = Very specific with details**

---

#### 5️⃣ الانخراط (ENGAGEMENT) - هل تحافظ الإجابة على الانخراط؟
Does the response maintain conversation momentum? Does it ask natural follow-ups? Is it friendly?

❌ **سيئة / Poor example:**
"السعر 500 دولار"
→ إجابة قصيرة جداً، لا تحافظ على الحوار

✓ **ممتازة / Excellent example:**
"السعر 500 دولار. هل تريد لون أسود أو أبيض؟ وهل تريد حماية إضافية للشاشة؟"
→ الإجابة تحافظ على الحوار وتسأل متابعات

**Scale: 1 = Kills conversation | 5 = Very engaging**

---

### التعليمات العام / General Instructions

1. **اقرأ المحادثة كاملة** - اقرأ تبادل العميل والموظف بحذر
2. **فكر في منظور العميل** - هل تشعر أن الموظف يساعدك؟
3. **استخدم المقياس 1-5** - كن واقعياً في تقييمك
4. **التعليقات اختيارية** - أضف ملاحظات إذا أردت توضيح رأيك
5. **لا توجد إجابات صحيحة وخاطئة** - تقييمك الشخصي مهم

---

**أنت مستعد! ابدأ بالمحادثة الأولى أدناه.**
**You're ready! Start with the first conversation below.**
```

---

## PHASE 4: Conversation Sections (60-90 minutes)

### Step 7: Create Conversation Template (Do this 25 times)

For **EACH of the 25 conversations**:

#### A. Add Section Header
- [ ] Click **"Add item"** → **Section**
- [ ] **Title**: `المحادثة رقم X / Conversation X` (e.g., "المحادثة رقم 1 / Conversation 1")
- [ ] **Description**: (Leave empty or add: "Please rate this conversation on the 5 criteria below")

#### B. Display Conversation Text
- [ ] Click **"Add item"** → **Paragraph**
- [ ] **Question**: (Leave blank or type "  ")
- [ ] **Description**: Paste the **full conversation text** from the `25_CONVERSATIONS_FOR_HUMAN_EVALUATION.md` file
- [ ] Set **Required: NO**

#### C. Add 5 Rating Questions
For each conversation, add 5 **Linear Scale (1-5)** questions:

**Question 1: Relevance**
```
الملاءمة / Relevance
To what extent does this response address the customer's question directly?
Question type: Linear scale
Scale: 1 to 5
(1 = Not relevant at all, 5 = Perfectly relevant)
Required: YES
```

**Question 2: Fluency**
```
الطلاقة / Fluency
How grammatically correct and natural is the Arabic language?
Question type: Linear scale
Scale: 1 to 5
(1 = Very poor Arabic, 5 = Excellent Arabic)
Required: YES
```

**Question 3: Persuasiveness**
```
الإقناعية / Persuasiveness
To what degree does this response try to convince the customer to buy?
Question type: Linear scale
Scale: 1 to 5
(1 = Not persuasive, 5 = Very persuasive)
Required: YES
```

**Question 4: Specificity**
```
التحديد / Specificity
How specific are the details in this response (names, numbers, specs)?
Question type: Linear scale
Scale: 1 to 5
(1 = Very generic, 5 = Very specific with details)
Required: YES
```

**Question 5: Engagement**
```
الانخراط / Engagement
Does this response maintain conversation momentum and stay friendly?
Question type: Linear scale
Scale: 1 to 5
(1 = Kills conversation, 5 = Very engaging)
Required: YES
```

#### D. Add Optional Comments
- [ ] Click **"Add item"** → **Short Answer**
- [ ] **Question**: تعليقات إضافية (اختياري) / Additional Comments (Optional)
- [ ] **Description**: Any additional thoughts about this conversation?
- [ ] Set **Required: NO**

#### E. Add Page Break
- [ ] Click **"Add item"** → **Page Break**
- [ ] This separates conversations for clarity

#### F: Repeat Steps A-E for Conversations 2-25
- [ ] Use 25_CONVERSATIONS_FOR_HUMAN_EVALUATION.md as reference

---

## PHASE 5: Final Section (5 minutes)

### Step 8: Add Thank You Section
- [ ] Click **"Add item"** → **Section**
- [ ] **Title**: شكراً لك! / Thank You!
- [ ] **Description**:
```
شكراً لك على استكمال التقييم!

تقييمك القيّم سيساعدنا في تحسين نظام البيع الآلي.
هذه البيانات ستُستخدم للبحث الأكاديمي فقط.
سيتم الحفاظ على سرية البيانات الشخصية.

---

Thank you for completing the evaluation!

Your valuable feedback will help us improve the automated sales system.
This data will be used for academic research only.
Personal information will be kept confidential.
```

---

## PHASE 6: Verification & Testing (10 minutes)

### Step 9: Preview Form
- [ ] Click **"Preview"** (eye icon, top right)
- [ ] Check that:
  - [ ] Title displays correctly
  - [ ] Instructions are clear
  - [ ] All 25 conversations are present
  - [ ] All 5 rating questions appear for each conversation
  - [ ] Page breaks work correctly
  - [ ] Arabic text displays properly (check RTL)

### Step 10: Test Form Submission
- [ ] Click **"Send"** (top right)
- [ ] Send form to yourself or a test user
- [ ] Complete form fully from start to finish
- [ ] Verify all responses appear in Google Sheets
- [ ] Check that data exports correctly

---

## PHASE 7: Distribution (Day 1)

### Step 11: Get Shareable Link
- [ ] Click **"Send"** (top right)
- [ ] Click **Link icon** (first option)
- [ ] Enable **"Anyone with the link can respond"**
- [ ] Copy link: `https://forms.google.com/...`

### Step 12: Share Form
- [ ] Send email to 3-5 native Arabic speakers with:
  - [ ] Form link
  - [ ] Deadline (recommend: 1-2 weeks)
  - [ ] Estimated time (30-45 minutes)
  - [ ] Brief explanation of research purpose
  
**Sample Email Template** (bilingual):

```
---

الموضوع: طلب تقييم محادثات الذكاء الاصطناعي
Subject: Request to Evaluate AI Sales Conversations

---

صديقي / صديقتي،

أعمل على بحث أكاديمي لتحسين نظام البيع الآلي باللغة العربية.

أطلب منك توفير 30-45 دقيقة لتقييم 25 محادثة موجزة.
لا تحتاج أي خبرة سابقة - فقط قراءة طبيعية والحكم على جودة النص.

رابط النموذج: [FORM_LINK]
الموعد النهائي: [DATE]

شكراً على تعاونك!

---

Dear Friend,

I'm working on academic research to improve an Arabic-language automated sales system.

I need 30-45 minutes from you to evaluate 25 brief conversations.
No prior experience needed - just natural reading and quality judgment.

Form link: [FORM_LINK]
Deadline: [DATE]

Thank you for your participation!
```

---

## PHASE 8: Data Collection & Monitoring (Ongoing)

### Step 13: Monitor Responses
- [ ] Click **"Responses"** tab in Google Forms
- [ ] Check daily for new submissions
- [ ] Look for **Response Summary** chart

### Step 14: Export Responses Weekly
- [ ] Click **"Responses"** tab
- [ ] Click **Sheet icon** (top right) → Linked Google Sheet
- [ ] The sheet is automatically updated with each response
- [ ] **Name your sheet**: `Human_Evaluation_Responses` (if not named already)

### Step 15: Follow Up (After 1 week)
- [ ] If fewer than 2 responses: Send reminder email
- [ ] If fewer than 3 responses by deadline: Send final reminder

---

## PHASE 9: Data Analysis (After Collection Complete)

### Step 16: Export Final Data
- [ ] Open Google Sheet with responses
- [ ] **File** → **Download** → **CSV**
- [ ] Save as: `human_evaluation_responses_[DATE].csv`

### Step 17: Calculate Inter-Rater Reliability
Use the spreadsheet to calculate **Fleiss' Kappa** or **Intraclass Correlation (ICC)**:

- [ ] For each conversation and criterion, note all evaluator scores
- [ ] Calculate average score per criterion
- [ ] Calculate standard deviation per criterion
- [ ] Calculate Fleiss' Kappa:
  - If ICC > 0.7: **Good agreement** ✓
  - If ICC 0.5-0.7: **Moderate agreement** ⚠
  - If ICC < 0.5: **Poor agreement** ❌

### Step 18: Compare with GPT-4 Scores
- [ ] Create comparison table:
  - Column A: Criterion name
  - Column B: Human average rating
  - Column C: GPT-4 average rating
  - Column D: Difference

### Step 19: Calculate Criterion Correlations
- [ ] Check which criteria correlate strongly (should be different)
- [ ] Example: Do poorly-rated conversations on "Persuasiveness" also score low on "Engagement"?

---

## FINAL CHECKLIST

### Before Distribution:
- [ ] Form title set correctly
- [ ] Instructions section complete with examples
- [ ] All 25 conversations added with full dialogue
- [ ] All 5 rating questions (with 1-5 scale) for each conversation
- [ ] Page breaks between conversations
- [ ] Thank you section added
- [ ] Preview checked for Arabic display
- [ ] Test submission completed
- [ ] Google Sheet auto-created
- [ ] Shareable link generated

### Before Analysis:
- [ ] At least 2 evaluators completed form
- [ ] All responses visible in Google Sheet
- [ ] Data exported to CSV
- [ ] No missing or invalid responses (all required questions answered)
- [ ] Evaluator IDs/tracks noted (Evaluator 1, 2, 3, etc.)

### For Thesis Integration:
- [ ] Inter-rater reliability (ICC/Kappa) calculated
- [ ] Average scores per criterion calculated
- [ ] Comparison with GPT-4 scores completed
- [ ] Findings documented in new section of Chapter 6:
  - "6.4 Human Evaluation Results"
  - Shows inter-rater reliability
  - Shows average human scores
  - Shows comparison with GPT-4
  - Discusses agreement/disagreement patterns
- [ ] Human evaluation cites in Chapter 7 conclusion

---

## Time Estimation

| Phase | Time |
|-------|------|
| Phase 1: Form Setup | 15 min |
| Phase 2: Demographics | 5 min |
| Phase 3: Instructions | 5 min |
| Phase 4: Conversations (25×) | 90 min |
| Phase 5: Final Section | 5 min |
| Phase 6: Testing | 10 min |
| Phase 7: Distribution | 15 min |
| **TOTAL SETUP** | **~2.5 hours** |
| Phase 8-9: Data Collection | 7-14 days (ongoing) |
| Phase 9: Data Analysis | 2-3 hours |
| **TOTAL PROJECT** | **~2.5-3 weeks** |

---

## Common Mistakes to Avoid

1. ❌ **Using "Checkboxes" instead of "Linear Scale"** → Use ONLY Linear Scale for ratings
2. ❌ **Not including conversation text** → Evaluators MUST see full dialogue
3. ❌ **Shuffling conversations** → Keep sequential for consistency
4. ❌ **Missing page breaks** → Add them to avoid overwhelming evaluators
5. ❌ **Making all questions optional** → Rating questions MUST be required
6. ❌ **Using English-only descriptions** → Use Arabic + English throughout
7. ❌ **Forgetting to create Google Sheet** → Do this in Settings before distribution
8. ❌ **Not testing form** → Always fill out completely before distribution

---

## Support Resources

- **Google Forms Help**: https://support.google.com/docs/answer/7032287
- **Arabic RTL Support**: Check "Report" settings for proper text alignment
- **Inter-Rater Reliability**: 
  - Python: `statsmodels.stats.inter_rater.fleiss_kappa()`
  - Excel: See instructions in GitHub link below
  - Online calculator: https://www.wessa.net/rwasp_intraclasscoef.wasp

---

## Next Steps After This Checklist

1. ✅ Complete **all steps 1-10** to set up form
2. ✅ Do 1-2 test submissions to verify
3. ✅ Send form to evaluators (Step 11-12)
4. ✅ Monitor responses daily (Step 13 onwards)
5. ✅ Once all responses collected: Run analysis (Step 16-19)
6. ✅ Write "6.4 Human Evaluation Results" section in thesis Chapter 6
7. ✅ Update Chapter 7 conclusion with human evaluation findings

