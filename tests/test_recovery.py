"""Fingerprint checks detect changed content even when restore row counts agree."""
from pathlib import Path
import importlib.util
from decimal import Decimal
import pytest

spec=importlib.util.spec_from_file_location('health_recovery_drill',Path(__file__).resolve().parents[1]/'scripts/recovery_drill.py')
recovery=importlib.util.module_from_spec(spec);spec.loader.exec_module(recovery)

class Connection:
 def __init__(self,rows,column='VALUE'):self.rows=rows;self.column=column
 def cursor(self):return Cursor(self)
class Cursor:
 def __init__(self,connection):self.connection=connection;self.metadata=False
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def execute(self,sql,**kwargs):self.metadata=sql.startswith('SELECT column_name');return self
 def fetchall(self):return [(self.connection.column,'CLOB')]
 def __iter__(self):return iter(self.connection.rows)
def fingerprint(rows,column='VALUE'):
 return recovery.fingerprints(Connection(rows,column),'HBR_1234567890ABCDEF',['SAMPLE'])['SAMPLE']

def test_row_order_does_not_change_content_fingerprint():
 assert fingerprint([('uno',),('due',)])==fingerprint([('due',),('uno',)])
def test_same_row_count_with_corrupted_content_is_detected():
 first=fingerprint([('Francesco Bonavolontà',)])
 changed=fingerprint([('Francesco Bonavolonta',)])
 assert first['rows']==changed['rows'] and first['sha256']!=changed['sha256']
def test_duplicate_rows_are_part_of_the_comparison():
 assert fingerprint([('a',),('a',)])['sha256']!=fingerprint([('a',)])['sha256']
def test_column_names_are_part_of_the_comparison():
 assert fingerprint([('a',)],'FIRST')['sha256']!=fingerprint([('a',)],'SECOND')['sha256']
def test_numbers_keep_precision_and_types_remain_distinct():
 values=[None,'',False,0,'0',Decimal('9007199254740992'),Decimal('9007199254740993')]
 assert len({repr(recovery.canonical(v)) for v in values})==len(values)
def test_untrusted_identifier_is_rejected_before_any_sql():
 with pytest.raises(ValueError):recovery.ident('HEALTH;DROP USER HEALTH CASCADE')
