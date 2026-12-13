NATIVE LEDGER OPERATION CONTRACT 002

عنوان: قرارداد رسمی عملیات مستقل دفترکل بومی
شناسه: NATIVE_LEDGER_OPERATION_CONTRACT_002
وضعیت: DRAFT — PENDING APPROVAL
مخزن مالک: "2FUN-OS"
سند مبنا: "NATIVE_LEDGER_TECHNICAL_DESIGN_001.md"
مدل معماری پیشنهادی: Operation-Oriented — Option B
تاریخ: 2026-12-04
دامنه: بازنگری قرارداد عمومی اجرای عملیات Native Ledger
وضعیت پیاده‌سازی: NOT IMPLEMENTED

---

1. هدف

این سند قرارداد پیشنهادی عملیات مستقل Native Ledger را تعریف می‌کند.

هدف، حذف وابستگی مصرف‌کنندگان مالی، به‌ویژه Finance، به چرخه تراکنش، اتصال خام دیتابیس، SQL و جزئیات Storage است.

در این مدل:

- Finance عملیات مالی را درخواست می‌کند.
- Finance Adapter درخواست‌ها را به قرارداد رسمی تبدیل می‌کند.
- NativeLedgerEngine مالک اجرای عملیات و چرخه تراکنش است.
- StorageBackend فقط در محدوده داخلی Engine فعالیت می‌کند.
- هیچ اتصال خام دیتابیس یا دستور SQL به Finance ارائه نمی‌شود.

این سند پیشنهاد بازنگری سند فنی مصوب 001 است و تا زمان تصویب نهایی، جایگزین آن محسوب نمی‌شود.

2. اصول معماری

1. فقط یک Native Ledger رسمی وجود دارد.
2. NativeLedgerEngine مالک اجرای عملیات و مدیریت تراکنش است.
3. Finance از طریق قرارداد رسمی عملیات با Native Ledger ارتباط برقرار می‌کند.
4. Finance نباید اتصال خام SQLite یا SQL دریافت کند.
5. هر عملیات نوشتنی باید اتمیک باشد.
6. عملیات ترکیبی باید به‌صورت یک فرمان مستقل و اتمیک اجرا شوند.
7. درخواست تکراری نباید اثر مالی تکراری ایجاد کند.
8. Finance Adapter مسئول تبدیل دقیق Drika به واحد پایه است.
9. هیچ گردکردن پنهانی در تبدیل مبلغ مجاز نیست.
10. قواعد موجود دفترکل باید حفظ شوند، مگر اینکه تغییر آن‌ها مستقلاً تصویب شود.

3. مسئولیت اجزا

مؤلفه| مسئولیت
Finance Domain| تعریف قصد و قواعد کسب‌وکار
Finance Adapter| تبدیل مدل‌ها و فراخوانی قرارداد رسمی
Native Ledger Contracts| تعریف ورودی، خروجی و خطاها
NativeLedgerEngine| اعتبارسنجی و اجرای عملیات
StorageBackend| ذخیره‌سازی و اجرای اتمیک
Native Ledger| مرجع رسمی مانده‌ها و سوابق مالی

Finance Adapter نباید مالک چرخه تراکنش، ذخیره‌سازی یا قواعد نهایی دفترکل باشد.

4. قرارداد عملیات نوشتنی

4.1 صدور دارایی

ورودی پیشنهادی:

@dataclass(frozen=True)
class IssueRequest:
    operation_id: str
    recipient: str
    amount_base_units: int

خروجی پیشنهادی:

@dataclass(frozen=True)
class IssuanceRecord:
    operation_id: str
    recipient: str
    amount_base_units: int
    issued_supply_after: int

امضای عملیات:

engine.issue(request: IssueRequest) -> IssuanceRecord

قواعد:

- مبلغ باید عدد صحیح مثبت باشد.
- شناسه عملیات الزامی است.
- محدودیت عرضه باید رعایت شود.
- ثبت صدور و به‌روزرسانی عرضه باید اتمیک باشند.

4.2 انتقال دارایی

ورودی پیشنهادی:

@dataclass(frozen=True)
class TransferRequest:
    operation_id: str
    sender: str
    recipient: str
    amount_base_units: int

خروجی پیشنهادی:

@dataclass(frozen=True)
class TransferRecord:
    operation_id: str
    sender: str
    recipient: str
    amount_base_units: int

امضای عملیات:

engine.transfer(request: TransferRequest) -> TransferRecord

قواعد:

- فرستنده و گیرنده باید متفاوت باشند.
- مبلغ باید مثبت باشد.
- موجودی فرستنده باید کافی باشد.
- شناسه تکراری با محتوای متفاوت باید رد شود.
- تغییر مانده‌ها و ثبت سابقه باید اتمیک باشند.

4.3 انتقال همراه کارمزد

این عملیات باید یک فرمان مستقل باشد.

ورودی پیشنهادی:

@dataclass(frozen=True)
class TransferWithFeeRequest:
    operation_id: str
    sender: str
    recipient: str
    amount_base_units: int
    fee_recipient: str
    resource_units: int
    fee_base_units: int

خروجی پیشنهادی:

@dataclass(frozen=True)
class TransferWithFeeRecord:
    operation_id: str
    transfer: TransferRecord
    fee_payment: FeePaymentRecord

امضای عملیات:

engine.transfer_with_fee(
    request: TransferWithFeeRequest
) -> TransferWithFeeRecord

قواعد:

- مبلغ انتقال باید مثبت باشد.
- صفر بودن resource_units مطابق رفتار فعلی مجاز است.
- صفر بودن fee_base_units مطابق رفتار فعلی مجاز است.
- موجودی فرستنده باید مبلغ انتقال و کارمزد را پوشش دهد.
- محدودیت‌های مربوط به دریافت‌کننده کارمزد باید حفظ شوند.
- ثبت انتقال، پرداخت کارمزد و تغییر مانده‌ها باید در یک تراکنش مشترک انجام شوند.
- شکست هر بخش باید موجب Rollback کامل شود.

### 4.4 قرارداد اتمیک صدور و ثبت وضعیت انتشار 2FUNC

صدور 2FUNC و ثبت وضعیت انتشار آن، یک عملیات منطقی واحد هستند و باید در یک تراکنش اتمیک انجام شوند.

الزامات:

1. ثبت رکورد صدور در Native Ledger و ثبت وضعیت انتشار باید در یک تراکنش مشترک انجام شوند.
2. شکست هر یک از مراحل پیش از Commit باید موجب Rollback کامل هر دو تغییر شود.
3. هیچ وضعیت نهایی مجاز نیست که در آن فقط یکی از دو رکورد ثبت شده باشد.
4. شناسه صدور، گیرنده، مبلغ و مرحله انتشار باید با یکدیگر تطبیق داده شوند.
5. اجرای مجدد درخواست یکسان نباید صدور یا ثبت انتشار تکراری ایجاد کند.
6. نتیجه عملیات با شناسه یکتا باید قابل بازیابی باشد؛ از جمله در وضعیت نامشخص بودن نتیجه Commit.
7. NativeLedgerEngine مالک اجرای تراکنش و ذخیره‌سازی است.
8. TwoFuncIssuanceCoordinator مالک سیاست و هماهنگی انتشار باقی می‌ماند، اما نباید مستقیماً SQL اجرا کند، اتصال دیتابیس دریافت کند یا چرخه تراکنش را مدیریت کند.
9. این بازطراحی نباید قواعد اقتصادی، برنامه انتشار، محدودیت عرضه یا نتایج صحیح فعلی را تغییر دهد.

این قرارداد باید تضمین‌های مصوب بخش 5 سند NATIVE_LEDGER_TECHNICAL_DESIGN_001.md را حفظ کند.

این بخش به‌تنهایی مجوز تغییر کد یا داده‌های موجود نیست.

5. قرارداد عملیات خواندنی

امضاهای پیشنهادی:

engine.balance_of(account: str) -> int

engine.issuance_for(
    operation_id: str
) -> IssuanceRecord | None

engine.fee_payment_for(
    operation_id: str
) -> FeePaymentRecord | None

engine.transaction_exists(
    operation_id: str
) -> bool

engine.issued_supply() -> int

engine.remaining_supply() -> int

قواعد:

- تمام مبالغ با واحد پایه صحیح بازگردانده می‌شوند.
- عملیات خواندنی نباید اتصال خام یا SQL در اختیار Finance قرار دهند.
- transaction_exists باید تمام انواع عملیات ثبت‌شده را پوشش دهد؛ این تصمیم در انتظار تصویب نهایی است.

6. Idempotency

Idempotency به معنی جلوگیری از اجرای اثر مالی تکراری در صورت ارسال مجدد درخواست است.

قواعد پیشنهادی:

1. هر عملیات نوشتنی دارای operation_id یکتا است.
2. تکرار شناسه با محتوای یکسان، نتیجه قبلی را بازمی‌گرداند.
3. تکرار شناسه با محتوای متفاوت رد می‌شود.
4. نتیجه عملیات و اطلاعات Idempotency باید در همان تراکنش مالی ثبت شوند.
5. ارسال مجدد پس از Commit نباید اثر مالی جدید ایجاد کند.
6. شکست پیش از Commit نباید اثر مالی ناقص باقی بگذارد.

شناسه عملیات در مدل پیشنهادی بین صدور، انتقال و انتقال همراه کارمزد مشترک است.

7. قرارداد خطاها

کدهای پیشنهادی:

کد| مفهوم
INVALID_REQUEST| درخواست نامعتبر
INSUFFICIENT_BALANCE| موجودی ناکافی
DUPLICATE_OPERATION| شناسه تکراری با محتوای متفاوت
OPERATION_NOT_FOUND| عملیات یافت نشد
ASSET_LIMIT_EXCEEDED| عبور از محدودیت عرضه
INVALID_CONVERSION| تبدیل واحد نامعتبر یا غیردقیق
ATOMIC_OPERATION_FAILED| شکست عملیات اتمیک
STORAGE_FAILURE| خطای ذخیره‌سازی

خطاهای داخلی Storage نباید مستقیماً به Finance منتقل شوند.

ساختار نهایی سلسله‌مراتب خطاها در طراحی تفصیلی تعیین خواهد شد.

8. قرارداد NativeLedgerEngine

پروتکل پیشنهادی:

class NativeLedgerEngine(Protocol):

    def issue(
        self,
        request: IssueRequest
    ) -> IssuanceRecord:
        ...

    def transfer(
        self,
        request: TransferRequest
    ) -> TransferRecord:
        ...

    def transfer_with_fee(
        self,
        request: TransferWithFeeRequest
    ) -> TransferWithFeeRecord:
        ...

    def balance_of(self, account: str) -> int:
        ...

    def issuance_for(
        self,
        operation_id: str
    ) -> IssuanceRecord | None:
        ...

    def fee_payment_for(
        self,
        operation_id: str
    ) -> FeePaymentRecord | None:
        ...

    def transaction_exists(
        self,
        operation_id: str
    ) -> bool:
        ...

    def issued_supply(self) -> int:
        ...

    def remaining_supply(self) -> int:
        ...

موارد زیر نباید در رابط مصرف‌کننده Finance وجود داشته باشند:

- connect()
- storage_transaction()
- commit()
- rollback()
- connection
- execute(sql)

مدیریت تراکنش فقط در داخل Engine انجام می‌شود.

9. مسئولیت Finance Adapter

Finance Adapter باید:

1. درخواست دامنه Finance را دریافت کند.
2. اعتبارسنجی اولیه انجام دهد.
3. Drika را با دقت کامل به واحد پایه تبدیل کند.
4. در صورت غیردقیق بودن تبدیل، درخواست را رد کند.
5. مدل رسمی درخواست را بسازد.
6. عملیات Engine را فراخوانی کند.
7. پاسخ رسمی را به مدل Finance تبدیل کند.
8. خطاهای رسمی را به مصرف‌کننده Finance منتقل کند.

Adapter نباید مستقیماً با SQLite، SQL یا StorageBackend ارتباط برقرار کند.

10. واحد مبلغ

پیشنهاد این سند:

- تمام عملیات رسمی Engine با عدد صحیح واحد پایه کار کنند.
- تبدیل Drika به واحد پایه در Finance Adapter انجام شود.
- هیچ گردکردن یا از دست رفتن دقت مجاز نیست.
- مقادیر غیردقیق باید رد شوند.
- قواعد فعلی صفر بودن کارمزد و resource_units حفظ شوند.

این تصمیم باید با مدل‌های موجود و قراردادهای Decimal فعلی OS تطبیق داده شود.

11. اتمیک‌بودن عملیات

NativeLedgerEngine مالک چرخه کامل تراکنش است.

در transfer_with_fee موارد زیر باید در یک مرز تراکنش باشند:

1. اعتبارسنجی انتقال.
2. اعتبارسنجی کارمزد.
3. تغییر مانده فرستنده.
4. تغییر مانده گیرنده.
5. تغییر مانده دریافت‌کننده کارمزد.
6. ثبت سابقه انتقال.
7. ثبت سابقه پرداخت کارمزد.
8. ثبت شناسه و نتیجه عملیات.

شکست هر مرحله پیش از Commit باید از باقی‌ماندن آثار مالی ناقص جلوگیری کند.

12. سازگاری با پیاده‌سازی فعلی

مؤلفه| جهت پیشنهادی
native_ledger.py| حفظ قواعد مالی فعلی
persistent_native_ledger.py| حذف دسترسی مستقیم Finance به SQL
FinanceLedgerAdapter| مصرف‌کننده قرارداد رسمی عملیات
engine.py| مالک اجرای پایدار و تراکنش داخلی
transaction.py| عدم ارائه Transaction به Finance
contracts.py| تکمیل مدل‌های ورودی، خروجی و پروتکل‌ها

هیچ تغییری در فایل‌ها یا داده‌های فعلی صرفاً بر اساس این سند مجاز نیست.

هرگونه مهاجرت باید با حفظ سوابق و داده‌های قبلی انجام شود.

13. آزمون‌های پذیرش

شناسه| معیار
NL-001| Finance به اتصال خام SQLite دسترسی ندارد
NL-002| Finance برای عملیات دفترکل SQL مستقیم اجرا نمی‌کند
NL-003| صدور اتمیک است
NL-004| انتقال اتمیک است
NL-005| انتقال همراه کارمزد اتمیک است
NL-006| شکست عملیات آثار مالی ناقص باقی نمی‌گذارد
NL-007| صدور تکراری اثر مالی تکراری ندارد
NL-008| انتقال تکراری اثر مالی تکراری ندارد
NL-009| شناسه یکسان با محتوای متفاوت رد می‌شود
NL-010| محدودیت عرضه حفظ می‌شود
NL-011| کارمزد صفر و resource_units صفر پشتیبانی می‌شوند
NL-012| سوابق و داده‌های قبلی حفظ می‌شوند
NL-013| تبدیل Drika دقیق است
NL-014| قرارداد مصرف‌کننده مستقل از SQLite است

صرف تعریف کلاس‌ها یا پروتکل‌ها برای تأیید این معیارها کافی نیست. آزمون واقعی و شواهد یکپارچگی لازم است.

14. محدوده خارج از این سند

این سند مجوز موارد زیر نیست:

- پیاده‌سازی اجماع بلاکچین.
- پیاده‌سازی شبکه یا Peer.
- تغییر رفتار Exchange.
- ایجاد دفترکل مالی دوم.
- ایجاد UVI Ledger موازی.
- مهاجرت تأییدنشده پایگاه داده.
- تغییر تأییدنشده چرخه تراکنش یا StorageBackend.
- توسعه اجزای نامرتبط اکوسیستم.

15. تصمیم‌های نهایی و وضعیت تعیین تکلیف
1. سازوکار هش و شناسه‌های فعلی عملیات حفظ شوند و هیچ سازوکار جایگزینی ایجاد نشود. یکتایی مشترک شناسه میان تمام انواع عملیات باید با شواهد پیاده‌سازی موجود احراز شود؛ این موضوع هنوز تأیید فنی نشده است.
2. transaction_exists تمام انواع عملیات مالی، از جمله صدور، انتقال و پرداخت کارمزد را پوشش دهد.
3. انتقال همراه کارمزد یک شناسه عملیات مشترک داشته باشد و سابقه کارمزد به همان عملیات ارجاع دهد؛ ثبت یا لغو هر دو باید اتمیک باشد.
4. واحد رسمی مبلغ در Engine عدد صحیح واحد پایه 2FUNC باشد و تبدیل Drika فقط در Finance Adapter انجام شود.

16. وضعیت تصویب و پیاده‌سازی

موضوع| وضعیت
اصل Single Native Ledger| APPROVED
معماری Option B| APPROVED
عدم دسترسی Finance به اتصال خام| APPROVED
مالکیت تراکنش توسط Engine| APPROVED
چهار تصمیم اولیه معماری| APPROVED
تصمیم‌های ۲ تا ۴ بخش ۱۵| APPROVED؛ حفظ سازوکار تصمیم ۱| APPROVED؛ احراز یکتایی مشترک| PENDING
قرارداد کامل این سند| DRAFT
پیاده‌سازی| NOT IMPLEMENTED
آزمون یکپارچگی| NOT TESTED
AD001| OPEN

قاعده تصویب: شروع پیاده‌سازی منوط به بررسی و تصویب صریح قرارداد کامل و تصمیم‌های باقی‌مانده است.

---

پایان سند
