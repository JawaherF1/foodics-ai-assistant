# Foodics — مرجع الهوية البصرية للواجهة (Design System Reference)

> **المصدر:** قراءة مباشرة لـ CSS والـ computed styles من:
> 1. الموقع التسويقي `www.foodics.com` (EN + AR) — مبني على WordPress + Elementor.
> 2. لوحة التحكم الفعلية للمنتج `console.foodics.com` — مبنية على **Tailwind** ولها palette رسمية.
>
> **تاريخ الفحص:** 2026-11-27، عرض شاشة 1440px.
>
> **الرموز:** ✅ = قيمة مقروءة حرفيًا من CSS/computed style · 🔶 = استنتاج من الصور أو من النمط العام.
>
> **توصية أساسية:** إذا كان مشروع التقييم **أداة/لوحة تحكم** (Dashboard, Chat, Admin) فاعتمدي **قسم Console (§2)** كمرجع أول لأنه هو "شكل المنتج" الذي يعرفه فريق Foodics. واستخدمي **قسم الموقع (§3)** لو كانت صفحة هبوط/تسويقية.

---

## 0. الخلاصة في 10 أسطر

| العنصر | القيمة |
|---|---|
| الخط اللاتيني | **IBM Plex Sans** ✅ |
| الخط العربي | **IBM Plex Sans Arabic** ✅ |
| اللون الأساسي (Brand Purple) | **`#440099`** ✅ |
| Hover للأساسي | `#312490` (الموقع) / `#230575` (Console) ✅ |
| لون النص الأساسي | `#2E2D2C` (الموقع) / `#1C1C1E` (Console) ✅ |
| النص الثانوي | `#808080` (الموقع) / `#8E8E93`–`#636366` (Console) ✅ |
| خلفية رمادية للأقسام/الكروت | `#F2F2F2` (الموقع) / `#F2F2F7` (Console) ✅ |
| Radius | أزرار/حقول/كروت = **8px** (Console) أو **10px** (الموقع)، بلوكات كبيرة 20–35px ✅ |
| عرض المحتوى | **1140px** max ✅ |
| الإيموجي | **لا يوجد إيموجي إطلاقًا** في الموقع ولا اللوحة ✅ — الأيقونات Font Awesome + صور منتجات (mockups) |

---

## 1. الخطوط (Typography)

### 1.1 العائلات ✅
| الاستخدام | الخط | ملاحظات |
|---|---|---|
| عربي | `"IBM Plex Sans Arabic", sans-serif` | محمّل بأوزان 100–700 (المستخدم فعليًا: 400, 500, 600, 700) |
| لاتيني | `"IBM Plex Sans", sans-serif` | المستخدم فعليًا: 400, 500, 600, 700 |
| Console stack | `"IBM Plex Sans", "IBM Plex Sans Arabic", sans-serif` | سطر واحد يخدم اللغتين — **انسخيه كما هو** |

**Google Fonts import:**
```html
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap" rel="stylesheet">
```

> ⚠️ الموقع يطلب أحيانًا `font-weight: 800/900` لكن IBM Plex Sans Arabic أقصى وزن له 700، فالمتصفح يعرضه 700. **لا تستخدمي أكثر من 700.**

### 1.2 Type scale — لوحة التحكم (Console, Tailwind) ✅
تسمية على طريقة Apple HIG، وهي أنسب لواجهة تطبيق:

| Token | Size | Line-height | الاستخدام |
|---|---|---|---|
| `large-title` | 34px (2.125rem) | 48px | عنوان صفحة رئيسي |
| `title-1` | 28px (1.75rem) | 40px | عنوان قسم |
| `title-2` | 22px (1.375rem) | 32px | عنوان كرت/مودال |
| `title-3` | 20px (1.25rem) | 32px | عنوان فرعي ("Login To Your Account") |
| `body` | 16px (1rem) | 24px | النص الأساسي، الـ labels (بوزن 700) |
| `callout` | 15px (0.9375rem) | 24px | نص الأزرار (w700) والروابط |
| `footnote` | 14px (0.875rem) | 24px | نص الحقول (inputs بـ 14/20) |
| `caption-1` | 12px (0.75rem) | 16px | تلميحات، شارات |
| `caption-2` | 10px (0.625rem) | 16px | نصوص صغيرة جدًا |

الأوزان في Console: 400 للنص، **700** للـ labels والأزرار.

### 1.3 Type scale — الموقع التسويقي ✅
| العنصر | EN (size/line-height, weight) | AR |
|---|---|---|
| H1 (Hero) | 56/56, w800→700, center | 72/82, w900→700, center |
| H2 (قسم مركزي) | 40/60, w600, center | 40/50, w700 |
| H2/H3 (قسم جانبي) | 32/42, w600, start | 27/37, w600 |
| H4 عنوان كرت/قائمة | 16/24, w600 | 16/24, w600 |
| Body كبير (وصف قسم) | 20/30 w400 أو 18/27 | 20/37 w400 |
| Body افتراضي | **18px / 27px, w400** (من الـ kit) | نفس |
| نص الكروت/الشهادات | 14/27 w400 – 13/19.5 | 14/27 |
| Caption / وصف قائمة | 12/16 w400، لون `#808080` | نفس |
| روابط الـ Nav | 13.5/18 w600، `rgba(46,45,44,.85)` | نفس |
| Top bar (أرقام الهواتف) | 14px w500، `#440099` | نفس |

> 🔶 لاحظي: العربي يُعطى **line-height أكبر** (≈1.85 للنص، ≈1.15 للعناوين) — مهم للقراءة.

---

## 2. لوحة التحكم (console.foodics.com) — نظام الألوان الرسمي ✅

هذه palette Tailwind مقروءة من `app.css` الخاص بالمنتج:

### 2.1 Primary (البنفسجي)
| Token | Hex | الاستخدام |
|---|---|---|
| `primary-100` | `#E1D6FF` | خلفيات خفيفة، selected row (يُستخدم بشفافية 25–40%) |
| `primary-200` | `#A38EDE` | حدود ناعمة، disabled |
| `primary-300` | `#7457C5` | hover فاتح |
| **`primary-400`** | **`#440099`** | **اللون الأساسي — الأزرار، الروابط، focus** |
| `primary-500` | `#230575` | hover/pressed للزر الأساسي |

### 2.2 Secondary (الأزرق)
| Token | Hex |
|---|---|
| `secondary-100` | `#CCE2FF` |
| `secondary-200` | `#78C4DD` (نفس الـ light-blue في الموقع) |
| `secondary-300` | `#1877F2` |
| `secondary-400` | `#004FB5` |
| `secondary-500` | `#002C66` |

### 2.3 Gray (محايد — مطابق لرماديات iOS)
| Token | Hex | الاستخدام |
|---|---|---|
| `gray-100` | `#F2F2F7` | خلفية الصفحة/الأقسام، hover صفوف |
| `gray-200` | `#E5E5EA` | فواصل |
| `gray-300` | `#D1D1D6` | حدود، shadow-sm |
| `gray-400` | `#C7C7CC` | |
| `gray-500` | `#AEAEB2` | **حدود الحقول (inputs)** |
| `gray-600` | `#8E8E93` | placeholder، نص ثانوي |
| `gray-700` | `#636366` | border الحقل عند focus |
| `gray-800` | `#48484A` | |
| `gray-900` | `#3A3A3C` | |
| `gray-1000` | `#1C1C1E` | **لون النص الأساسي** |
| border default | `#D6DBE7` | لون الـ border الافتراضي في Tailwind preflight |

### 2.4 States (حالات)
| الحالة | 400 (خلفية) | 500 (أساسي) | 600 (hover) |
|---|---|---|---|
| Positive / نجاح | `#E6FFEC` | `#248A3D` | `#1E7734` |
| Negative / خطأ | `#FFE5E8` | `#D70015` | `#BB0011` |
| Warning / تحذير | `#FFF2E5` | `#FF800A` | `#DE6E07` |
| Alert / تنبيه أصفر | `#FFFBE5` | `#FFD60A` | `#E5BF00` |

نمط الـ badge/alert 🔶: خلفية `-400` + نص `-500`، و hover للخلفية `-400/50`.

### 2.5 Radius / Shadow (Console) ✅
| Token | قيمة | الاستخدام |
|---|---|---|
| `rounded-sm` | 2px | |
| `rounded` | 4px | |
| `rounded-md` | 6px | |
| **`rounded-lg`** | **8px** | **الأزرار والحقول والكروت (مقاسة فعليًا)** |
| `rounded-xl` | 12px | |
| `rounded-full` | 9999px | أفاتار، شارات |
| `shadow-sm` | `0 1px 0 0 #D1D1D6` | خط سفلي للـ header/صفوف |
| **`shadow-md`** | `-1px 1px 4px 0 #170D4742` | **الزر الأساسي** |
| `shadow-lg` | `0 4px 20px 0 #26262626, 2px 0 3px 0 #2626261A` | كرت/مودال/dropdown |

### 2.6 Layout (Console) ✅
- `--sidebar-width: 296px` (القائمة الجانبية).
- Max widths المستخدمة: `max-w-lg` 512px (فورم)، `2xl` 672، `4xl` 896، `5xl` 1024، `6xl` 1152، `7xl` 1280.
- Spacing: سلم Tailwind الافتراضي (4px). الأكثر استخدامًا: 4, 8, 12, 16, 24, 32, 48px (`1,2,3,4,6,8,12`).

### 2.7 مكونات Console (مقاسة) ✅
**Input:**
```
height 40px · padding 8px · radius 8px · border 1px solid #AEAEB2
bg #FFFFFF · text 14px/20px #1C1C1E · placeholder #8E8E93 🔶
:focus → border-color #636366
.input--highlight:focus → border-color #440099
```
**Label:** 16px/24px, weight 700, `#1C1C1E`، فوق الحقل مع مسافة ~8px.

**Primary button:**
```
height 40px · padding 8px 16px · radius 8px · bg #440099 · text #FFF 15px/24px w700
shadow: -1px 1px 4px 0 rgba(23,13,71,.26)
:hover → bg #230575
```
**Login card 🔶:** أبيض، radius 8px، padding ~24px، shadow-lg، عرض ~360px وسط الصفحة، والشعار فوقه.

**الروابط الثانوية:** 15px w400 لون النص الأساسي (ليست بنفسجية في الـ Console).

---

## 3. الموقع التسويقي (www.foodics.com)

### 3.1 الألوان العامة (Elementor Global Kit) ✅
| الاسم | Hex | الاستخدام الفعلي |
|---|---|---|
| Primary | `#440099` | الأزرار، الروابط، أرقام الهاتف، حدود الزر الثانوي |
| Accent / Hover | `#312490` | hover للأزرار |
| Text dark | `#2E2D2C` | العناوين والنص الأساسي |
| Text muted | `#808080` | الأوصاف والفقرات الثانوية (أكثر لون نص استخدامًا!) |
| Light blue | `#78C4DD` | لمسات ثانوية |
| Gray light | `#E3E8EC` | |
| Gray border | `#C9CCCF` | |
| Section bg | `#F2F2F2` | الـ top bar، بلوكات المنتج، كروت الشهادات، الفوتر |
| Lavender tint | `#EDE9F8` | خلفية بنفسجية فاتحة |
| Blue tint | `#F0F9FB` | خلفية زرقاء فاتحة |
| White | `#FFFFFF` | الخلفية الأساسية |
| Nav text | `rgba(46,45,44,.85)` | روابط القائمة |

> الموقع **لا يستخدم gradients** ✅. ألوان مسطحة (flat) فقط. البنفسجي الغامق يظهر كبلوك كامل فقط في صورة قسم "اطلب عرض".

### 3.2 Spacing ✅
- Widget gap الافتراضي: **20px** (بين العناصر عموديًا).
- Flex gaps الشائعة: **5px, 10px, 20px**.
- Padding الكروت: **25px** (شهادات)، **40px** (mega menu)، 20px/10px داخلي.
- Padding الأقسام أفقيًا يعتمد على النسبة: `2%`–`4%`–`7%` من العرض (≈28/57/100px عند 1440).
- المسافة بين الأقسام الرئيسية 🔶: ~60–100px عموديًا.

🔶 سلم موحّد مقترح يطابق الموقع: `4, 5, 8, 10, 12, 16, 20, 24, 25, 30, 40, 60, 80, 100`.

### 3.3 Container & Breakpoints ✅
| | القيمة |
|---|---|
| Container max-width | **1140px** |
| Tablet | `max-width: 970px` → container 1024px |
| Mobile | `max-width: 768px` → container 767px |
| Nav collapse | `max-width: 1285px` (القائمة تتحول hamburger) |

### 3.4 Radius ✅
| القيمة | أين |
|---|---|
| **10px** | الأزرار، كروت الشهادات، صور المنتج، عناصر الـ mega menu (الأكثر شيوعًا) |
| 14px | صور |
| 20px | الـ mega menu dropdown، صورة الـ Hero |
| 30px / 35px | بلوكات الأقسام الرمادية الكبيرة (Feature panels) |
| 50% | أفاتار الشهادات |
| 15px | حقول فورم HubSpot |

### 3.5 Shadows ✅ (قليلة جدًا — التصميم flat)
- Dropdown/mega menu: `3px 3px 10px 0 rgba(0,0,0,.16)`
- كرت مرفوع: `3px 3px 10px 0 rgba(0,0,0,.2)`
- ظل ناعم: `0 0 10px 0 rgba(0,0,0,.12)`

### 3.6 الأزرار ✅
| Variant | Style | Hover |
|---|---|---|
| **Primary** | bg `#440099`، نص أبيض، border 2px `#440099`، radius 10px | bg + border `#312490` |
| **Outline / Secondary** | bg شفاف/أبيض، نص `#440099`، border **2px** `#440099`، radius 10px | يمتلئ `#312490` والنص أبيض |
| **Text link** ("Learn more") | `#440099`، underline، 14px w600–700 | 🔶 لون أغمق |

| Size | Font | Padding | Height |
|---|---|---|---|
| **Small** (Header) | 13px/20px w800(→700) | 12px 20px (outline: 10px 24px) | 44px |
| **Large** (Hero/CTA) | 18px/24px w600 | 12px 20px | 52px |

- Transition: `background .3s, border .3s, box-shadow .3s, transform .4s` ✅.
- لا `text-transform`، لا letter-spacing ✅.
- الأزرار عادة **زوج**: Primary + Outline جنب بعض، gap 10px.

### 3.7 الكروت ✅
**Testimonial card:** bg `#F2F2F2`، radius 10px، padding 25px، بدون ظل، نص 13–14px `#808080`، تحتها أفاتار دائري 40px + اسم (w600, `#2E2D2C`) + اسم المطعم (12px `#808080`). Grid 3 أعمدة بعرض ~353px.

**Feature block (Zigzag):** صورة منتج داخل مربع `#F2F2F2` بـ radius 10px، والنص بالجانب الآخر (H3 32px + فقرة 14px + "Learn more"). الصورة والنص يتبادلان اليمين/اليسار كل قسم.

**Big panel:** bg `#F2F2F2`، radius 35px، عرض 1120px، padding 30px، فيه نص + زر Primary + صورة أجهزة.

### 3.8 Header / Nav ✅
1. **Top bar:** ارتفاع 48px، bg `#F2F2F2`، أرقام الدعم لكل دولة بلون `#440099` 14px w500 مع أيقونة هاتف (`fa-phone-volume`)، تفصلها `|`.
2. **Main header:** أبيض، ارتفاع ~80px، الشعار يسار (EN) / يمين (AR)، الروابط 13.5px w600، يمين: زر "Talk to sales" (Primary small) + "Login" (Outline small) + مبدّل اللغة (علم + "عربي"/"English").
3. **Mega menu:** dropdown أبيض بعرض 1140px، padding 40px، radius 20px، ظل `3px 3px 10px rgba(0,0,0,.16)`، Grid 3 أعمدة؛ كل عنصر = صورة منتج مصغرة 96×96 + عنوان 16px w600 `#2E2D2C` + وصف 12px `#808080`؛ hover العنصر: bg `#F2F2F2` radius 10px.
4. Nav hover: لون النص يصبح `#2E2D2C` كامل (من .85 opacity).
5. Header **غير sticky** (position static) ✅.

### 3.9 Footer ✅
bg `#F2F2F2`، padding ≈ `57px 100px 28px`، أعمدة روابط، سطر قانوني لـ Foodics Pay، ثم شريط سفلي: "Foodics © 2026. All Rights Reserved." + أيقونات سوشال (Font Awesome brands) لونها رمادي ← hover `#440099`.

### 3.10 الفورم (HubSpot في الموقع) ✅
Input: ارتفاع 40px، bg `#F5F8FA`، border 1px `#CBD6E2`، radius 15px، padding 0 15px. Label 16px w500 `#363437` مع نجمة حمراء `*` للحقل الإلزامي. Layout عمودين. حقل الهاتف = select الدولة + `+966`.
> 🔶 هذا ستايل HubSpot الافتراضي وليس من هوية Foodics — **استخدمي ستايل Console للحقول بدلًا منه.**

---

## 4. الأيقونات، الإيموجي، والصور

### 4.1 الإيموجي ❗
فحصت نص الصفحتين (EN + AR) برمجيًا: **صفر إيموجي** (الرمز الوحيد هو ©). وكذلك لوحة التحكم.
**التوصية:** لا تستخدمي إيموجي في الواجهة. إذا احتجتِ عنصرًا تعبيريًا، استخدمي أيقونة خطية/solid بلون `#440099` أو صورة منتج.

### 4.2 الأيقونات ✅
- **Font Awesome 6 (Solid + Brands)**: `fa-phone-volume`, `fa-bars`, `fa-whatsapp`, `fa-facebook-f`, `fa-instagram`, `fa-linkedin`, `fa-twitter`.
- Chevron للقوائم المنسدلة (`icon-down-arrow1`).
- زر WhatsApp عائم أسفل يمين الشاشة (أخضر).
- 🔶 بديل خفيف مناسب لـ React/Tailwind: **Lucide** أو **Heroicons** بحجم 16–20px و stroke 1.5–2، لون `currentColor`.

### 4.3 الصور ✅/🔶
- **صور منتج (mockups):** أجهزة POS، تابلت، كيوسك، شاشة مطبخ، جوال — على خلفية رمادية فاتحة أو مقصوصة بدون خلفية. هذا هو "الأسلوب البصري" الأساسي بدل الرسومات.
- **صور واقعية:** موظفين وعملاء خليجيين (ثوب، شماغ، عباية) في مطاعم/مقاهي حديثة، إضاءة دافئة ✅ (Hero).
- **شعارات العملاء:** شبكة شعارات (Starbucks, Dunkin', Cinnabon…) في carousel.
- **شعارات تكاملات:** مربعات ملونة بلون كل تطبيق (App Marketplace).
- لا رسومات (illustrations) كرتونية، لا 3D، لا Lottie ✅.
- لقطات الـ UI داخل الصور: خلفية بيضاء، لمسات بنفسجية، كروت بارزة بلون بنفسجي (مثل "Loyalty Balance").

---

## 5. RTL والعربية ✅
- `<html lang="ar" dir="rtl">` — الموقع يقلب كامل الـ layout (الشعار يمين، الأزرار يسار).
- نفس المكونات والألوان؛ الخط يتغير إلى IBM Plex Sans Arabic.
- Text-align = `start` (يعمل تلقائيًا مع RTL).
- الأرقام تبقى أرقام لاتينية (8001000119) حتى في العربي ✅.
- العلامة بالعربي "فودكس"، ويخلطون أحيانًا "فودكس Pay".

**قواعد تنفيذ:**
- استخدمي **logical properties** (`ms-*/me-*`, `ps-*/pe-*`, `start/end` في Tailwind) بدل left/right.
- اقلبي أيقونات الاتجاه (أسهم، chevrons) بـ `rtl:rotate-180`.
- زيدي line-height للعربي (body ≈ 1.8).

---

## 6. نبرة النصوص (Microcopy) ✅/🔶
**الإنجليزي:** مهني، واثق، موجّه للنتيجة، جمل قصيرة، Title Case في العناوين.
- أمثلة حقيقية: "Talk to sales"، "Try Foodics in action"، "Learn more"، "Discover Foodics Pay"، "Stay in Control, Whenever, Wherever."، "Be Part of 40,000+ Restaurants Thriving with Foodics!"

**العربي:** فصحى مبسّطة، بصيغة الأمر المهذب للمستخدم (أنتَ/مطعمك).
- "اطلب عرض النظام"، "جرب نظام فودكس"، "الدخول"، "اعرف المزيد"، "تحكم بعمليات مطعمك على الدوام ومن أي مكان"، "شارك أكثر من 40,000 مطعم نجاحهم مع فودكس!"

**قواعد 🔶:**
- خاطبي **صاحب المطعم** مباشرة ("مطعمك"، "عملاءك").
- ركّزي على: السهولة، التحكم، النمو، السرعة، الدقة.
- علامة تعجب مسموحة في العناوين التحفيزية فقط.
- CTA: فعل + كائن قصير (2–4 كلمات).

---

## 7. Design Tokens جاهزة

### 7.1 CSS Variables
```css
:root {
  /* Fonts */
  --font-sans: "IBM Plex Sans", "IBM Plex Sans Arabic", sans-serif;
  --font-ar:   "IBM Plex Sans Arabic", "IBM Plex Sans", sans-serif;

  /* Brand – Primary (purple) */
  --primary-100: #E1D6FF;
  --primary-200: #A38EDE;
  --primary-300: #7457C5;
  --primary-400: #440099;   /* main brand */
  --primary-500: #230575;   /* hover (console) */
  --primary-hover-web: #312490; /* hover (marketing site) */
  --primary-tint: #EDE9F8;

  /* Secondary (blue) */
  --secondary-100: #CCE2FF;
  --secondary-200: #78C4DD;
  --secondary-300: #1877F2;
  --secondary-400: #004FB5;
  --secondary-500: #002C66;
  --secondary-tint: #F0F9FB;

  /* Neutrals */
  --gray-100: #F2F2F7;
  --gray-200: #E5E5EA;
  --gray-300: #D1D1D6;
  --gray-400: #C7C7CC;
  --gray-500: #AEAEB2;
  --gray-600: #8E8E93;
  --gray-700: #636366;
  --gray-800: #48484A;
  --gray-900: #3A3A3C;
  --gray-1000: #1C1C1E;

  /* Semantic */
  --bg: #FFFFFF;
  --bg-subtle: #F2F2F2;      /* marketing sections/cards */
  --text: #2E2D2C;           /* marketing; use --gray-1000 in app UI */
  --text-muted: #808080;
  --border: #D1D1D6;
  --border-input: #AEAEB2;

  /* States */
  --positive-bg: #E6FFEC; --positive: #248A3D; --positive-hover: #1E7734;
  --negative-bg: #FFE5E8; --negative: #D70015; --negative-hover: #BB0011;
  --warning-bg:  #FFF2E5; --warning:  #FF800A; --warning-hover:  #DE6E07;
  --alert-bg:    #FFFBE5; --alert:    #FFD60A; --alert-hover:    #E5BF00;

  /* Radius */
  --radius-sm: 4px;
  --radius-md: 8px;    /* app buttons/inputs/cards */
  --radius-lg: 10px;   /* marketing buttons/cards */
  --radius-xl: 20px;   /* dropdowns, hero image */
  --radius-2xl: 35px;  /* big section panels */
  --radius-full: 9999px;

  /* Shadows */
  --shadow-sm: 0 1px 0 0 #D1D1D6;
  --shadow-btn: -1px 1px 4px 0 rgba(23, 13, 71, 0.26);
  --shadow-lg: 0 4px 20px 0 rgba(38, 38, 38, 0.15), 2px 0 3px 0 rgba(38, 38, 38, 0.10);
  --shadow-dropdown: 3px 3px 10px 0 rgba(0, 0, 0, 0.16);

  /* Layout */
  --container: 1140px;
  --sidebar: 296px;
  --control-h: 40px;

  /* Motion */
  --transition: background-color .3s, border-color .3s, box-shadow .3s, color .3s;
}

html[dir="rtl"] body { font-family: var(--font-ar); line-height: 1.8; }
body { font-family: var(--font-sans); color: var(--gray-1000); background: var(--bg); font-size: 16px; line-height: 1.5; }
```

### 7.2 Tailwind theme (v3 `tailwind.config.js`)
```js
/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx,vue}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"IBM Plex Sans"', '"IBM Plex Sans Arabic"', "sans-serif"],
        ar:   ['"IBM Plex Sans Arabic"', '"IBM Plex Sans"', "sans-serif"],
      },
      fontSize: {
        "large-title": ["2.125rem", "3rem"],
        "title-1":     ["1.75rem", "2.5rem"],
        "title-2":     ["1.375rem", "2rem"],
        "title-3":     ["1.25rem", "2rem"],
        body:          ["1rem", "1.5rem"],
        callout:       ["0.9375rem", "1.5rem"],
        footnote:      ["0.875rem", "1.5rem"],
        "caption-1":   ["0.75rem", "1rem"],
        "caption-2":   ["0.625rem", "1rem"],
      },
      colors: {
        primary:   { 100: "#E1D6FF", 200: "#A38EDE", 300: "#7457C5", 400: "#440099", 500: "#230575", DEFAULT: "#440099", tint: "#EDE9F8" },
        secondary: { 100: "#CCE2FF", 200: "#78C4DD", 300: "#1877F2", 400: "#004FB5", 500: "#002C66", tint: "#F0F9FB" },
        gray: {
          100: "#F2F2F7", 200: "#E5E5EA", 300: "#D1D1D6", 400: "#C7C7CC", 500: "#AEAEB2",
          600: "#8E8E93", 700: "#636366", 800: "#48484A", 900: "#3A3A3C", 1000: "#1C1C1E",
        },
        ink:      { DEFAULT: "#2E2D2C", muted: "#808080" }, // marketing text
        surface:  { DEFAULT: "#FFFFFF", subtle: "#F2F2F2" },
        positive: { 400: "#E6FFEC", 500: "#248A3D", 600: "#1E7734" },
        negative: { 400: "#FFE5E8", 500: "#D70015", 600: "#BB0011" },
        warning:  { 400: "#FFF2E5", 500: "#FF800A", 600: "#DE6E07" },
        alert:    { 400: "#FFFBE5", 500: "#FFD60A", 600: "#E5BF00" },
      },
      borderRadius: {
        DEFAULT: "8px",
        card: "10px",
        panel: "20px",
        section: "35px",
      },
      boxShadow: {
        sm: "0 1px 0 0 #D1D1D6",
        md: "-1px 1px 4px 0 #170D4742",
        lg: "0 4px 20px 0 #26262626, 2px 0 3px 0 #2626261A",
        dropdown: "3px 3px 10px 0 rgba(0,0,0,.16)",
      },
      maxWidth: { container: "1140px" },
      spacing: { sidebar: "296px" },
      screens: { nav: "1286px" }, // marketing nav collapses below this
    },
  },
  plugins: [],
};
```

### 7.3 مكونات جاهزة (Tailwind classes)
```html
<!-- Primary button -->
<button class="h-10 px-4 rounded-lg bg-primary-400 text-white text-callout font-bold shadow-md
               hover:bg-primary-500 transition-colors disabled:bg-primary-200">Log In</button>

<!-- Outline button -->
<button class="h-10 px-4 rounded-lg border-2 border-primary-400 text-primary-400 text-callout font-bold
               hover:bg-primary-500 hover:border-primary-500 hover:text-white transition-colors">Learn more</button>

<!-- Ghost / text link -->
<a class="text-primary-400 font-semibold underline underline-offset-2 hover:text-primary-500">Learn more</a>

<!-- Input + label -->
<label class="block mb-2 text-body font-bold text-gray-1000">Email</label>
<input class="w-full h-10 p-2 rounded-lg border border-gray-500 bg-white text-footnote text-gray-1000
              placeholder:text-gray-600 focus:outline-none focus:border-primary-400" placeholder="address@foodics.com" />

<!-- Card (app) -->
<div class="bg-white rounded-lg shadow-lg p-6">…</div>

<!-- Card (marketing / testimonial) -->
<div class="bg-surface-subtle rounded-card p-[25px] text-sm text-ink-muted">…</div>

<!-- Status badges -->
<span class="px-2 py-0.5 rounded-full text-caption-1 bg-positive-400 text-positive-500">Active</span>
<span class="px-2 py-0.5 rounded-full text-caption-1 bg-negative-400 text-negative-500">Failed</span>
<span class="px-2 py-0.5 rounded-full text-caption-1 bg-warning-400 text-warning-500">Pending</span>

<!-- Table row hover / selected -->
<tr class="border-b border-gray-200 hover:bg-gray-100 aria-selected:bg-primary-100/30">…</tr>
```

---

## 8. Checklist سريع قبل تسليم أي شاشة
- [ ] الخط IBM Plex Sans / Arabic فقط، وزن ≤ 700.
- [ ] لون واحد بارز فقط: `#440099`. لا gradients، لا ألوان عشوائية.
- [ ] الأزرار/الحقول ارتفاع 40px و radius 8px (أو 10px لصفحة تسويقية).
- [ ] خلفيات الأقسام `#F2F2F2`/`#F2F2F7` بدل الظلال الثقيلة.
- [ ] لا إيموجي. الأيقونات مونوكروم بنفس لون النص أو البنفسجي.
- [ ] الواجهة تعمل RTL (logical properties) والأرقام لاتينية.
- [ ] النصوص قصيرة وموجّهة لصاحب المطعم.
- [ ] لا تستخدمي شعار Foodics الحقيقي إلا إذا طلبه التقييم صراحة؛ استخدمي wordmark نصي بسيط.
