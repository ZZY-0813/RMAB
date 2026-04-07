"""
Biocode语法解析器
"""

import re
from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass

from ..models.biocode import (
    BiocodeProgram, BiocodeStatement, BiocodeBlock,
    StatementType, PrimitiveType, CompoundType,
    ResourceDecl, Location, Temperature, Duration
)


class ParseError(Exception):
    """解析错误"""
    pass


@dataclass
class Token:
    """词法单元"""
    type: str
    value: str
    line: int
    column: int


class Lexer:
    """词法分析器"""
    
    # 关键字
    KEYWORDS = {
        'chip', 'region', 'module', 'droplet',
        'create', 'move', 'split', 'merge', 'mix',
        'heat', 'cool', 'hold', 'sense', 'image', 'analyze',
        'seq', 'par', 'if', 'else', 'repeat', 'while',
        'after', 'within', 'deadline',
        'at', 'size', 'fluorescence', 'absorbance', 'electrochemical'
    }
    
    # 操作符
    OPERATORS = {'=', '(', ')', '{', '}', ',', ':', '.', '°', 'C'}
    
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.column = 1
        self.tokens: List[Token] = []
    
    def error(self, msg: str):
        raise ParseError(f"Line {self.line}, Column {self.column}: {msg}")
    
    def peek(self, offset: int = 0) -> Optional[str]:
        """查看当前字符"""
        pos = self.pos + offset
        if pos < len(self.source):
            return self.source[pos]
        return None
    
    def advance(self) -> str:
        """前进一个字符"""
        char = self.source[self.pos]
        self.pos += 1
        
        if char == '\n':
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        
        return char
    
    def skip_whitespace(self):
        """跳过空白字符"""
        while self.peek() and self.peek() in ' \t\n\r':
            self.advance()
    
    def skip_comment(self):
        """跳过注释"""
        if self.peek() == '/' and self.peek(1) == '/':
            while self.peek() and self.peek() != '\n':
                self.advance()
        elif self.peek() == '/' and self.peek(1) == '*':
            self.advance()  # /
            self.advance()  # *
            while self.peek():
                if self.peek() == '*' and self.peek(1) == '/':
                    self.advance()
                    self.advance()
                    break
                self.advance()
    
    def read_string(self) -> str:
        """读取字符串"""
        quote = self.advance()  # " or '
        value = ""
        
        while self.peek() and self.peek() != quote:
            if self.peek() == '\\':
                self.advance()
                escape = self.advance()
                if escape == 'n':
                    value += '\n'
                elif escape == 't':
                    value += '\t'
                else:
                    value += escape
            else:
                value += self.advance()
        
        if self.peek() != quote:
            self.error("Unterminated string")
        
        self.advance()  # closing quote
        return value
    
    def read_number(self) -> Token:
        """读取数字"""
        start_line = self.line
        start_col = self.column
        value = ""
        
        while self.peek() and (self.peek().isdigit() or self.peek() == '.'):
            value += self.advance()
        
        # 检查单位
        if self.peek() in 'smh' or (self.peek() == 'm' and self.peek(1) == 's'):
            value += self.advance()
            if self.peek() == 's' or self.peek() == 'n':
                value += self.advance()
        
        return Token('NUMBER', value, start_line, start_col)
    
    def read_identifier(self) -> Token:
        """读取标识符"""
        start_line = self.line
        start_col = self.column
        value = ""
        
        while self.peek() and (self.peek().isalnum() or self.peek() == '_'):
            value += self.advance()
        
        # 检查是否是关键字
        token_type = 'KEYWORD' if value in self.KEYWORDS else 'IDENTIFIER'
        
        return Token(token_type, value, start_line, start_col)
    
    def tokenize(self) -> List[Token]:
        """词法分析"""
        while self.peek():
            self.skip_whitespace()
            
            if not self.peek():
                break
            
            # 跳过注释
            if self.peek() == '/' and (self.peek(1) == '/' or self.peek(1) == '*'):
                self.skip_comment()
                continue
            
            start_line = self.line
            start_col = self.column
            char = self.peek()
            
            # 字符串
            if char in '"\'':
                value = self.read_string()
                self.tokens.append(Token('STRING', value, start_line, start_col))
            
            # 数字
            elif char.isdigit():
                self.tokens.append(self.read_number())
            
            # 标识符或关键字
            elif char.isalpha() or char == '_':
                self.tokens.append(self.read_identifier())
            
            # 操作符
            elif char in self.OPERATORS:
                self.advance()
                self.tokens.append(Token('OPERATOR', char, start_line, start_col))
            
            # 温度符号
            elif char == '°':
                self.advance()
                self.tokens.append(Token('OPERATOR', '°', start_line, start_col))
            
            else:
                self.error(f"Unexpected character: {char}")
        
        self.tokens.append(Token('EOF', '', self.line, self.column))
        return self.tokens


class BiocodeParser:
    """Biocode语法解析器"""
    
    def __init__(self):
        self.tokens: List[Token] = []
        self.pos = 0
        self.current_token: Optional[Token] = None
    
    def parse(self, source: str) -> Dict:
        """
        解析Biocode源代码
        
        Args:
            source: Biocode源代码
            
        Returns:
            AST (抽象语法树)
        """
        # 词法分析
        lexer = Lexer(source)
        self.tokens = lexer.tokenize()
        self.pos = 0
        self.current_token = self.tokens[0]
        
        # 语法分析
        return self.parse_program()
    
    def error(self, msg: str):
        if self.current_token:
            raise ParseError(
                f"Line {self.current_token.line}, Column {self.current_token.column}: {msg}"
            )
        else:
            raise ParseError(msg)
    
    def advance(self):
        """前进到下一个token"""
        self.pos += 1
        if self.pos < len(self.tokens):
            self.current_token = self.tokens[self.pos]
        else:
            self.current_token = None
    
    def expect(self, token_type: str, value: str = None) -> Token:
        """期望特定token"""
        if self.current_token is None:
            self.error(f"Expected {token_type}, got EOF")
        
        if self.current_token.type != token_type:
            self.error(f"Expected {token_type}, got {self.current_token.type}")
        
        if value and self.current_token.value != value:
            self.error(f"Expected '{value}', got '{self.current_token.value}'")
        
        token = self.current_token
        self.advance()
        return token
    
    def match(self, token_type: str, value: str = None) -> bool:
        """匹配token"""
        if self.current_token is None:
            return False
        
        if self.current_token.type != token_type:
            return False
        
        if value and self.current_token.value != value:
            return False
        
        return True
    
    def parse_program(self) -> Dict:
        """解析程序"""
        program = {
            "type": "program",
            "chip": None,
            "declarations": [],
            "statements": [],
            "constraints": []
        }
        
        while self.current_token and self.current_token.type != 'EOF':
            if self.match('KEYWORD', 'chip'):
                program["chip"] = self.parse_chip_decl()
            elif self.match('KEYWORD', 'region'):
                program["declarations"].append(self.parse_region_decl())
            elif self.match('KEYWORD', 'module'):
                program["declarations"].append(self.parse_module_decl())
            elif self.match('KEYWORD', 'droplet'):
                program["declarations"].append(self.parse_droplet_decl())
            elif self.match('KEYWORD', 'after') or self.match('KEYWORD', 'within') or self.match('KEYWORD', 'deadline'):
                program["constraints"].append(self.parse_constraint())
            else:
                stmt = self.parse_statement()
                if stmt:
                    program["statements"].append(stmt)
        
        return program
    
    def parse_chip_decl(self) -> Dict:
        """解析芯片声明"""
        self.expect('KEYWORD', 'chip')
        name = self.expect('IDENTIFIER').value
        
        self.expect('OPERATOR', '{')
        
        # 解析size
        self.expect('KEYWORD', 'size')
        self.expect('OPERATOR', '=')
        
        width = int(self.expect('NUMBER').value)
        self.expect('OPERATOR', ',')
        height = int(self.expect('NUMBER').value)
        
        self.expect('OPERATOR', '}')
        
        return {
            "type": "chip_decl",
            "name": name,
            "width": width,
            "height": height
        }
    
    def parse_region_decl(self) -> Dict:
        """解析区域声明"""
        self.expect('KEYWORD', 'region')
        name = self.expect('IDENTIFIER').value
        self.expect('OPERATOR', '=')
        
        # 解析位置范围
        loc = self.parse_location_range()
        
        return {
            "type": "region_decl",
            "name": name,
            "location": loc
        }
    
    def parse_module_decl(self) -> Dict:
        """解析模块声明"""
        self.expect('KEYWORD', 'module')
        name = self.expect('IDENTIFIER').value
        self.expect('OPERATOR', '=')
        
        module_type = self.expect('IDENTIFIER').value
        
        self.expect('KEYWORD', 'at')
        loc = self.parse_location()
        
        return {
            "type": "module_decl",
            "name": name,
            "module_type": module_type,
            "location": loc
        }
    
    def parse_droplet_decl(self) -> Dict:
        """解析液滴声明"""
        self.expect('KEYWORD', 'droplet')
        name = self.expect('IDENTIFIER').value
        self.expect('OPERATOR', '=')
        
        # 解析create调用
        self.expect('KEYWORD', 'create')
        self.expect('OPERATOR', '(')
        loc = self.parse_location()
        self.expect('OPERATOR', ')')
        
        return {
            "type": "droplet_decl",
            "name": name,
            "location": loc
        }
    
    def parse_location(self) -> Tuple[int, int]:
        """解析位置坐标"""
        self.expect('OPERATOR', '(')
        x = int(self.expect('NUMBER').value)
        self.expect('OPERATOR', ',')
        y = int(self.expect('NUMBER').value)
        self.expect('OPERATOR', ')')
        
        return (x, y)
    
    def parse_location_range(self) -> Dict:
        """解析位置范围"""
        start = self.parse_location()
        self.expect('OPERATOR', ':')
        end = self.parse_location()
        
        return {"start": start, "end": end}
    
    def parse_statement(self) -> Optional[Dict]:
        """解析语句"""
        if self.match('KEYWORD', 'seq'):
            return self.parse_seq_block()
        elif self.match('KEYWORD', 'par'):
            return self.parse_par_block()
        elif self.match('KEYWORD', 'repeat'):
            return self.parse_repeat_block()
        elif self.match('KEYWORD', 'if'):
            return self.parse_if_block()
        elif self.current_token and self.current_token.type == 'IDENTIFIER':
            # 可能是变量引用后跟操作
            return self.parse_primitive_op()
        elif self.match('KEYWORD'):
            # 基本操作
            return self.parse_primitive_op()
        
        return None
    
    def parse_seq_block(self) -> Dict:
        """解析顺序块"""
        self.expect('KEYWORD', 'seq')
        self.expect('OPERATOR', '{')
        
        statements = []
        while self.current_token and not self.match('OPERATOR', '}'):
            stmt = self.parse_statement()
            if stmt:
                statements.append(stmt)
        
        self.expect('OPERATOR', '}')
        
        return {
            "type": "seq_block",
            "statements": statements
        }
    
    def parse_par_block(self) -> Dict:
        """解析并行块"""
        self.expect('KEYWORD', 'par')
        self.expect('OPERATOR', '{')
        
        statements = []
        while self.current_token and not self.match('OPERATOR', '}'):
            stmt = self.parse_statement()
            if stmt:
                statements.append(stmt)
        
        self.expect('OPERATOR', '}')
        
        return {
            "type": "par_block",
            "statements": statements
        }
    
    def parse_repeat_block(self) -> Dict:
        """解析循环块"""
        self.expect('KEYWORD', 'repeat')
        self.expect('OPERATOR', '(')
        count = int(self.expect('NUMBER').value)
        self.expect('OPERATOR', ')')
        self.expect('OPERATOR', '{')
        
        statements = []
        while self.current_token and not self.match('OPERATOR', '}'):
            stmt = self.parse_statement()
            if stmt:
                statements.append(stmt)
        
        self.expect('OPERATOR', '}')
        
        return {
            "type": "repeat_block",
            "count": count,
            "statements": statements
        }
    
    def parse_if_block(self) -> Dict:
        """解析条件块"""
        self.expect('KEYWORD', 'if')
        self.expect('OPERATOR', '(')
        
        # 简化: 读取条件表达式
        condition = ""
        while self.current_token and not self.match('OPERATOR', ')'):
            condition += self.current_token.value + " "
            self.advance()
        
        self.expect('OPERATOR', ')')
        self.expect('OPERATOR', '{')
        
        then_statements = []
        while self.current_token and not self.match('OPERATOR', '}'):
            stmt = self.parse_statement()
            if stmt:
                then_statements.append(stmt)
        
        self.expect('OPERATOR', '}')
        
        # else块
        else_statements = []
        if self.match('KEYWORD', 'else'):
            self.advance()
            self.expect('OPERATOR', '{')
            
            while self.current_token and not self.match('OPERATOR', '}'):
                stmt = self.parse_statement()
                if stmt:
                    else_statements.append(stmt)
            
            self.expect('OPERATOR', '}')
        
        return {
            "type": "if_block",
            "condition": condition.strip(),
            "then": then_statements,
            "else": else_statements
        }
    
    def parse_primitive_op(self) -> Dict:
        """解析基本操作"""
        # 操作类型
        if self.match('KEYWORD'):
            op_type = self.current_token.value
            self.advance()
        elif self.match('IDENTIFIER'):
            # 可能是变量引用，后面应该有操作
            var_name = self.current_token.value
            self.advance()
            
            # 期望操作符
            if self.match('OPERATOR', '.'):
                self.advance()
                op_type = self.expect('IDENTIFIER').value
            else:
                self.error(f"Expected operation after variable {var_name}")
        else:
            return None
        
        self.expect('OPERATOR', '(')
        
        # 解析参数
        params = self.parse_arguments()
        
        self.expect('OPERATOR', ')')
        
        return {
            "type": op_type,
            "params": params
        }
    
    def parse_arguments(self) -> Dict:
        """解析参数列表"""
        params = {}
        
        if self.match('OPERATOR', ')'):
            return params
        
        # 第一个参数通常是液滴
        if self.match('IDENTIFIER'):
            params['droplet'] = self.current_token.value
            self.advance()
        
        # 更多参数
        while self.match('OPERATOR', ','):
            self.advance()
            
            if self.match('NUMBER'):
                # 可能是温度或时间
                value = self.current_token.value
                self.advance()
                
                # 检查单位
                if self.match('OPERATOR', '°'):
                    self.advance()
                    if self.match('KEYWORD', 'C'):
                        self.advance()
                    params['temperature'] = value + '°C'
                elif value.endswith('s') or value.endswith('min') or value.endswith('h'):
                    params['duration'] = value
                else:
                    params['value'] = value
            
            elif self.match('IDENTIFIER'):
                params['type'] = self.current_token.value
                self.advance()
            
            elif self.match('OPERATOR', '('):
                # 位置
                loc = self.parse_location()
                params['location'] = loc
        
        return params
    
    def parse_constraint(self) -> Dict:
        """解析约束"""
        constraint_type = self.current_token.value
        self.advance()
        
        self.expect('OPERATOR', '(')
        
        # 解析参数
        params = []
        while self.current_token and not self.match('OPERATOR', ')'):
            if self.match('IDENTIFIER'):
                params.append(self.current_token.value)
                self.advance()
            elif self.match('NUMBER'):
                params.append(self.current_token.value)
                self.advance()
            elif self.match('OPERATOR', ','):
                self.advance()
        
        self.expect('OPERATOR', ')')
        
        return {
            "type": constraint_type,
            "params": params
        }
