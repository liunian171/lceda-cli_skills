import re,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class PcbKickoffGateContractTest(unittest.TestCase):
    def test_skill_gate_precedes_rule_layers_and_blocks_writes(self):
        s=(ROOT/'SKILL.md').read_text(encoding='utf-8')
        gate=s.index('### 开画前强制确认')
        rules=s.index('### 先分清规则层次')
        self.assertLess(gate,rules)
        self.assertIn('docs/pcb-kickoff-checklist.md',s)
        for phrase in ('任何 PCB 写操作之前','仍需用户决定','必须实际向用户发问','未回复前','AI决定（非用户确认）','连续执行模式只免审查式阶段暂停'):
            self.assertIn(phrase,s)
    def test_checklist_has_user_decision_categories_and_examples(self):
        s=(ROOT/'docs/pcb-kickoff-checklist.md').read_text(encoding='utf-8')
        for heading in ('### K1','### K2','### K3','### K4','### K5','### K6'):
            self.assertIn(heading,s)
        for phrase in ('板框','层叠','Top-only','保护','交付','位号','未回复前','不得静默取默认','EDA 的默认 2 层'):
            self.assertIn(phrase,s)
        self.assertIn('L-165',s)
        self.assertIn('AI决定（非用户确认）',s)
    def test_active_instructions_and_process_reference_the_gate(self):
        a=(ROOT/'AGENTS.md').read_text(encoding='utf-8')
        self.assertIn('PCB 开画前先问再做',a)
        self.assertIn('Kickoff Gate',a)
        self.assertIn('docs/pcb-kickoff-checklist.md',a)
        p=(ROOT/'docs/pcb-design-process.md').read_text(encoding='utf-8')
        self.assertIn('P0 开画前确认门',p)
        self.assertIn('docs/pcb-kickoff-checklist.md',p)
        b=(ROOT/'docs/pcb-design-brief-template.md').read_text(encoding='utf-8')
        self.assertIn('开画前先问（强制）',b)
if __name__=='__main__': unittest.main()
