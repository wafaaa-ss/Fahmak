"""Create the requested openpyxl review workbook without replacing existing reviews."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.dataset import ROOT, COLUMNS, CHALLENGE_COLUMNS, LABELS, read_csv
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Protection
from openpyxl.formatting.rule import FormulaRule
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.workbook.properties import CalcProperties
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.utils import get_column_letter

SHEETS = ['Instructions','Intent_Definitions','Synthetic_All','Person_1_Review','Person_2_Review','Human_Collection_1','Human_Collection_2','Expert_Collection','Challenge_Questions','Statistics']

def style_sheet(ws, widths=None):
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 90
    ws.freeze_panes = 'C2'
    ws.auto_filter.ref = ws.dimensions
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.paperSize = ws.PAPERSIZE_A3
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = '1:1'
    for cell in ws[1]:
        cell.fill = PatternFill('solid', fgColor='175B64')
        cell.font = Font(name='Arial', size=11, bold=True, color='FFFFFF')
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    ws.row_dimensions[1].height = 32
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.font = Font(name='Arial', size=11, color='243746')
            cell.alignment = Alignment(horizontal='right', vertical='center', wrap_text=True)
            if cell.row % 2 == 0:
                cell.fill = PatternFill('solid', fgColor='EEF6F5')
        ws.row_dimensions[row[0].row].height = 44
    for index in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(index)].width = (widths or {}).get(index, 22)

def dropdown(ws, column, formula, end):
    validation = DataValidation(type='list', formula1=formula, allow_blank=True)
    validation.errorTitle = 'قيمة غير صالحة'
    validation.error = 'اختر قيمة من القائمة. يعيد سكربت الاستيراد التحقق من جميع القيم.'
    validation.showErrorMessage = True
    validation.errorStyle = 'stop'
    ws.add_data_validation(validation)
    validation.add(f'{column}2:{column}{end}')

def review_controls(ws, end):
    dropdown(ws, 'G', '"TRUE,FALSE"', end)
    dropdown(ws, 'I', '"pending,approved,rejected,needs_revision"', end)
    for status, color in [('approved','DDF1E5'), ('rejected','F8DBDB'), ('needs_revision','FFF0C2'), ('pending','E9EEF2')]:
        ws.conditional_formatting.add(f'G2:J{end}', FormulaRule(formula=[f'$I2="{status}"'], fill=PatternFill('solid', fgColor=color)))

def create_workbook(output):
    output = Path(output)
    if output.exists():
        raise FileExistsError('Refusing to overwrite a workbook that may contain human reviews')
    synthetic, _ = read_csv(ROOT/'data/synthetic/fahmak_synthetic_v0.1.csv')
    challenge, _ = read_csv(ROOT/'data/evaluation/challenge_questions_v0.1.csv')
    intents = json.loads((ROOT/'config/intents.json').read_text(encoding='utf-8'))
    wb = Workbook()
    wb.remove(wb.active)
    for name in SHEETS:
        wb.create_sheet(name)
    wb.calculation = CalcProperties(calcId=191029, fullCalcOnLoad=True)
    ws = wb['Instructions']
    ws.append(['الخطوة','التعليمات'])
    instructions = [
        ('الغرض','أداة مساعدة للتواصل فقط. لا تشخيص ولا علاج ولا اختراع إجابات للمريض.'),
        ('المصدر','كل الأسئلة الحالية اصطناعية كتبها AI في هذه الجلسة؛ لم يراجعها إنسان بعد. لا مصادر خارجية للبيانات.'),
        ('قبل الاطلاع على الأمثلة','اكتبوا الأسئلة البشرية باستقلال أولًا من تعريفات النوايا الخالية من الأمثلة. لا تفتحوا أوراق الاصطناعي أو الأمثلة قبل إتمام الجمع.'),
        ('الشخص الأول','اجمع 10 أسئلة مستقلة لكل فئة من أول 10 فئات في Human_Collection_1. الهدف 100 سؤال.'),
        ('الشخص الثاني','اجمع 10 أسئلة مستقلة لكل فئة من آخر 10 فئات في Human_Collection_2. الهدف 100 سؤال.'),
        ('المراجعة','Person_1_Review وPerson_2_Review هما المصدر المعتمد للقرارات. Synthetic_All مرجع ثابت فقط.'),
        ('الحقول المسموحة','في مراجعة الاصطناعي غيّر reviewed وreviewer وreview_status وnotes فقط. لا تغيّر النص أو الفئة أو المصدر أو group_id أو id.'),
        ('القرار','pending يقابله FALSE ومراجع فارغ؛ approved أو rejected أو needs_revision يقابلها TRUE ومعرّف مراجع بشري غير فارغ.'),
        ('تصحيح النص أو الفئة','اختر needs_revision واشرح المقترح في notes بدل تعديل النص أو intent. الاستيراد يرفض تعديل الحقول الأصلية.'),
        ('الهوية','استخدم معرّف فريق مستعار للمراجع. لا تدخل أسماء مرضى أو أرقام أو ملفات أو تسجيلات شخصية.'),
        ('المجموعات','group_id يجمع الترجمات وإعادة الصياغة القريبة؛ أمثلة مستقلة ذات معنى مختلف لها مجموعات مختلفة. ليس مجموعة واحدة لكل فئة.'),
        ('قوالب البشر','الأوراق البشرية منفصلة وفارغة من الأسئلة، مع id مسبق فقط. املأ النص والفئة واللهجة والمصدر والمجموعة وحالة المراجعة؛ لا تستخدم AI لتوليدها.'),
        ('الخبير','Expert_Collection فقط لأسئلة كتبها مختص فعليًا، source=expert. يظل التحقق من صفة الكاتب مسؤولية الفريق.'),
        ('التحديات','100 سؤال اصطناعي خارج ملف التدريب. المسارات المتوقعة سياسة مقترحة تحتاج مراجعة، وليست مخرجات نموذج منفذ.'),
        ('الإحصاءات','Statistics تقرأ قرارات أوراق المراجعة وتقدم الجمع البشري، ولا تعتمد على Synthetic_All لقرارات القبول.'),
        ('الاستيراد','احفظ نسخة ثم شغّل import_reviews.py --workbook <path> --dry-run. التصدير الحقيقي ينشئ مجلد إصدار جديد ولا يستبدل الأصول.'),
        ('تأكيد المعنى','كل خيار إجابة يحتاج اختيار المريض وتأكيده؛ الرغبة بالماء أو الأكل أو الحركة ليست إذنًا طبيًا لتنفيذها.'),
    ]
    for row in instructions:
        ws.append(row)
    style_sheet(ws, {1:30, 2:115})
    for i in range(2, ws.max_row+1):
        ws.row_dimensions[i].height = 54
    ws = wb['Intent_Definitions']
    definition_columns = list(intents[0])
    ws.append(definition_columns)
    for intent in intents:
        ws.append([json.dumps(intent[c], ensure_ascii=False) if isinstance(intent[c], (list,dict)) else intent[c] for c in definition_columns])
    style_sheet(ws, {1:12,2:29,3:25,4:42,5:65,6:75,7:90,8:65,9:90,10:45,11:24,12:65})
    for i in range(2, 22):
        ws.row_dimensions[i].height = 115
    wb.defined_names.add(DefinedName('IntentLabels', attr_text="'Intent_Definitions'!$B$2:$B$21"))
    wb.defined_names.add(DefinedName('Person1Labels', attr_text="'Intent_Definitions'!$B$2:$B$11"))
    wb.defined_names.add(DefinedName('Person2Labels', attr_text="'Intent_Definitions'!$B$12:$B$21"))
    for name, rows in [('Synthetic_All',synthetic), ('Person_1_Review',synthetic[:200]), ('Person_2_Review',synthetic[200:])]:
        ws = wb[name]
        ws.append(COLUMNS)
        for row in rows:
            ws.append([row[c] for c in COLUMNS])
        style_sheet(ws, {1:20,2:70,3:29,4:12,5:16,6:22,7:15,8:22,9:23,10:65})
        if name != 'Synthetic_All':
            review_controls(ws, 201)
            for row in ws.iter_rows(min_row=2, min_col=7, max_col=10):
                for cell in row:
                    cell.protection = Protection(locked=False)
            ws.protection.sheet = True
            ws.protection.autoFilter = False
            ws.protection.sort = False
        else:
            ws.protection.sheet = True
    for name, prefix, source, group in [('Human_Collection_1','F-H1','human','Person1Labels'), ('Human_Collection_2','F-H2','human','Person2Labels'), ('Expert_Collection','F-EX','expert','IntentLabels')]:
        ws = wb[name]
        ws.append(COLUMNS)
        for index in range(1,101):
            # None creates truly empty Excel cells. Empty-string inline cells
            # can be counted as nonblank by native Excel COUNTIFS("<>").
            ws.append([f'{prefix}-{index:04}'] + [None]*9)
        style_sheet(ws, {1:20,2:70,3:29,4:12,5:16,6:24,7:15,8:22,9:23,10:65})
        dropdown(ws, 'C', group, 101)
        dropdown(ws, 'D', '"PS,MSA"', 101)
        dropdown(ws, 'E', f'"{source}"', 101)
        review_controls(ws, 101)
        for row in ws.iter_rows(min_row=2, min_col=2):
            for cell in row:
                cell.protection = Protection(locked=False)
                cell.fill = PatternFill('solid', fgColor='FFFAE7')
        ws.protection.sheet = True
        ws.protection.autoFilter = False
    ws = wb['Challenge_Questions']
    ws.append(CHALLENGE_COLUMNS)
    for row in challenge:
        ws.append([row[c] for c in CHALLENGE_COLUMNS])
    style_sheet(ws, {1:20,2:70,3:22,4:65,5:20,6:100,7:18,8:22,9:75})
    ws.protection.sheet = True
    ws = wb['Statistics']
    ws.append(['المؤشر','القيمة','التعريف'])
    refs = ['Person_1_Review','Person_2_Review']
    def count(column, value, sheets=refs, end=201):
        return '+'.join(f'COUNTIFS(\'{s}\'!${column}$2:${column}${end},"{value}")' for s in sheets)
    metrics = [
        ('عدد الأسئلة الاصطناعية', "=COUNTA('Person_1_Review'!A2:A201)+COUNTA('Person_2_Review'!A2:A201)", 'لا يشمل التحدي أو صفوف الجمع الفارغة'),
        ('مقبولة', '='+count('I','approved'), 'قرارات أوراق المراجعة فقط'),
        ('مرفوضة', '='+count('I','rejected'), 'قرارات أوراق المراجعة فقط'),
        ('تحتاج تعديلًا', '='+count('I','needs_revision'), 'ليست بيانات مقبولة'),
        ('بانتظار المراجعة', '='+count('I','pending'), 'لا تُصدّر كبيانات مقبولة'),
        ('اكتمال المراجعة', '=IF(B2=0,0,SUM(B3:B5)/B2)', 'كل قرار غير pending، وليس نسبة القبول'),
        ('أسئلة بشرية مكتوبة', '=COUNTIFS(\'Human_Collection_1\'!B2:B101,"<>")+COUNTIFS(\'Human_Collection_2\'!B2:B101,"<>")', 'عدد النصوص المدخلة، لا يعني اجتياز التحقق'),
        ('الهدف البشري', 200, '10 أسئلة لكل فئة؛ 100 لكل عضو'),
        ('تقدم الجمع البشري', '=IF(B9=0,0,B8/B9)', 'المدخلات البشرية / الهدف'),
        ('أسئلة الخبير المكتوبة', '=COUNTIFS(\'Expert_Collection\'!B2:B101,"<>")', 'منفصلة عن هدف العضوين'),
        ('أسئلة التحدي', "=COUNTA('Challenge_Questions'!A2:A101)", 'مستقلة عن ملف التدريب'),
    ]
    for metric in metrics:
        ws.append(metric)
    ws.append(['اللهجة','العدد','الاصطناعي فقط'])
    for dialect in ['PS','MSA']:
        ws.append([dialect,'='+count('D',dialect),'من أوراق المراجعة'])
    ws.append(['المصدر','العدد','النصوص المدخلة فقط'])
    ws.append(['synthetic','='+count('E','synthetic'),'لا يتغير المصدر بعد مراجعة البشر'])
    for source, sheets in [('human',['Human_Collection_1','Human_Collection_2']),('expert',['Expert_Collection'])]:
        formula = '=' + '+'.join(f'COUNTIFS(\'{s}\'!$E$2:$E$101,"{source}",\'{s}\'!$B$2:$B$101,"<>")' for s in sheets)
        ws.append([source,formula,'ليس عدادًا للمراجعة المعتمدة'])
    ws.append(['intent','عدد الاصطناعي','عدد الجمع البشري'])
    for label in LABELS:
        human = '=' + '+'.join(f'COUNTIFS(\'{s}\'!$C$2:$C$101,"{label}",\'{s}\'!$B$2:$B$101,"<>")' for s in ['Human_Collection_1','Human_Collection_2'])
        ws.append([label,'='+count('C',label),human])
    style_sheet(ws, {1:36,2:25,3:75})
    ws['B7'].number_format = '0.0%'
    ws['B10'].number_format = '0.0%'
    ws.freeze_panes = 'A2'
    ws.sheet_properties.tabColor = '175B64'
    wb['Instructions'].sheet_properties.tabColor = '457F87'
    output.parent.mkdir(parents=True, exist_ok=True)
    # Reserve exclusively before writing; never replace a review workbook.
    with output.open('xb') as stream:
        wb.save(stream)
    return output

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'data/Fahmak_Dataset_Review.xlsx')
    args = parser.parse_args()
    print(create_workbook(args.output))
