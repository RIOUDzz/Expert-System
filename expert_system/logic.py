import re
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class ParsedRule:
    premises: List[str]
    connectors: List[str]  # ['AND', 'OR']
    conclusion: str
    priority: int = 0

class ParseError(Exception):
    pass

def parse_rule_text(text: str) -> ParsedRule:
    """
    Parses "SI premise1 ET premise2 ALORS conclusion"
    """
    text = text.strip()
    
    # Case insensitive split for SI and ALORS
    pattern = re.compile(r'SI\s+(.+?)\s+ALORS\s+(.+)', re.IGNORECASE)
    match = pattern.match(text)
    
    if not match:
        raise ParseError("Rule must follow format: SI <premises> ALORS <conclusion>")
    
    premises_part = match.group(1).strip()
    conclusion = match.group(2).strip()
    
    if not premises_part or not conclusion:
        raise ParseError("Premises and conclusion cannot be empty")
    
    # Split premises by ET/OU (AND/OR)
    # Using regex to capture delimiters
    parts = re.split(r'\s+(ET|OU|AND|OR)\s+', premises_part, flags=re.IGNORECASE)
    
    premises = []
    connectors = []
    
    # parts looks like: ["premise1", "ET", "premise2", "OU", "premise3"]
    for i in range(0, len(parts), 2):
        premises.append(parts[i].strip())
        if i + 1 < len(parts):
            conn = parts[i+1].upper()
            if conn in ['ET', 'AND']:
                connectors.append('AND')
            else:
                connectors.append('OR')
                
    return ParsedRule(premises=premises, connectors=connectors, conclusion=conclusion)

class InferenceEngine:
    def __init__(self, rules: List[ParsedRule]):
        self.rules = rules

    def run_forward(self, facts: List[str]):
        working_memory = set(f.strip().lower() for f in facts)
        fired_rules = []
        steps = []
        
        changed = True
        while changed:
            changed = False
            for i, rule in enumerate(self.rules):
                if i in fired_rules:
                    continue
                
                # Check if premises are matched
                if self._check_premises(rule, working_memory):
                    if rule.conclusion.lower() not in working_memory:
                        working_memory.add(rule.conclusion.lower())
                        fired_rules.append(i)
                        steps.append({
                            "rule": f"SI {' '.join([p + (' ' + rule.connectors[j] if j < len(rule.connectors) else '') for j, p in enumerate(rule.premises)])} ALORS {rule.conclusion}",
                            "conclusion": rule.conclusion
                        })
                        changed = True
                        break # Priority based: restart loop once a rule fires
        
        return list(working_memory), fired_rules, steps

    def run_backward(self, goal: str, facts: List[str]):
        working_memory = set(f.strip().lower() for f in facts)
        fired_rules = []
        steps = []
        
        def prove(target: str, visited=None):
            if visited is None: visited = set()
            target = target.strip().lower()
            
            if target in working_memory:
                return True
            
            if target in visited:
                return False
            
            visited.add(target)
            
            # Find rules that produce this target
            potential_rules = [r for r in self.rules if r.conclusion.lower() == target]
            
            for rule in potential_rules:
                # To prove the rule, we need to prove ALL its premises (for AND) or ONE (for OR)
                # Note: Simple implementation assumes all AND for step-by-step or complexity
                # But we'll try to prove all premises.
                
                satisfied = True
                for p in rule.premises:
                    if not prove(p, visited.copy()):
                        satisfied = False
                        break
                
                if satisfied:
                    working_memory.add(target)
                    steps.append({
                        "rule": f"SI {' AND '.join(rule.premises)} ALORS {rule.conclusion}",
                        "conclusion": target
                    })
                    return True
            
            return False

        success = prove(goal)
        return success, list(working_memory), steps

    def _check_premises(self, rule: ParsedRule, memory: set) -> bool:
        if not rule.premises:
            return False
            
        result = rule.premises[0].lower() in memory
        
        for i, connector in enumerate(rule.connectors):
            next_premise = rule.premises[i+1].lower() in memory
            if connector == 'AND':
                result = result and next_premise
            else:
                result = result or next_premise
                
        return result
