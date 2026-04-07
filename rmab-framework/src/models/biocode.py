"""
Biocode数据模型
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Union
from enum import Enum


class StatementType(Enum):
    """语句类型"""
    PRIMITIVE = "primitive"
    COMPOUND = "compound"
    DECLARATION = "declaration"
    CONSTRAINT = "constraint"


class PrimitiveType(Enum):
    """基本操作类型"""
    CREATE = "create"
    MOVE = "move"
    SPLIT = "split"
    MERGE = "merge"
    MIX = "mix"
    HEAT = "heat"
    COOL = "cool"
    HOLD = "hold"
    SENSE = "sense"
    IMAGE = "image"
    ANALYZE = "analyze"


class CompoundType(Enum):
    """复合结构类型"""
    SEQ = "seq"
    PAR = "par"
    IF = "if"
    REPEAT = "repeat"
    WHILE = "while"


@dataclass
class Location:
    """位置坐标"""
    x: int
    y: int
    
    def __repr__(self):
        return f"({self.x}, {self.y})"
    
    def __tuple__(self):
        return (self.x, self.y)


@dataclass
class Temperature:
    """温度值"""
    value: float
    unit: str = "°C"
    
    def __repr__(self):
        return f"{self.value}{self.unit}"


@dataclass
class Duration:
    """持续时间"""
    value: float
    unit: str = "s"
    
    def __repr__(self):
        return f"{self.value}{self.unit}"
    
    def to_seconds(self) -> float:
        """转换为秒"""
        unit_map = {
            "ms": 0.001,
            "s": 1,
            "sec": 1,
            "min": 60,
            "h": 3600
        }
        return self.value * unit_map.get(self.unit.lower(), 1)


@dataclass
class BiocodeStatement:
    """
    Biocode语句
    
    表示Biocode中的一个语句
    """
    type: StatementType
    subtype: Union[PrimitiveType, CompoundType, str]
    params: Dict[str, Any] = field(default_factory=dict)
    children: List['BiocodeStatement'] = field(default_factory=list)
    line: int = 0
    column: int = 0
    
    def is_primitive(self) -> bool:
        """是否是基本操作"""
        return self.type == StatementType.PRIMITIVE
    
    def is_compound(self) -> bool:
        """是否是复合结构"""
        return self.type == StatementType.COMPOUND
    
    def is_declaration(self) -> bool:
        """是否是声明"""
        return self.type == StatementType.DECLARATION


@dataclass
class BiocodeBlock:
    """
    Biocode代码块
    
    表示一个代码块 (seq, par, etc.)
    """
    block_type: CompoundType
    statements: List[BiocodeStatement] = field(default_factory=list)
    condition: Optional[str] = None  # for if/while
    repeat_count: Optional[int] = None  # for repeat
    
    def add_statement(self, statement: BiocodeStatement):
        """添加语句"""
        self.statements.append(statement)
    
    def __len__(self):
        return len(self.statements)


@dataclass
class ResourceDecl:
    """资源声明"""
    name: str
    resource_type: str  # chip, region, module, droplet
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ChipConfig:
    """芯片配置"""
    name: str
    width: int
    height: int
    
    def __repr__(self):
        return f"chip {self.name} {{ size = ({self.width}, {self.height}) }}"


@dataclass
class BiocodeProgram:
    """
    Biocode程序
    
    表示完整的Biocode程序
    """
    chip: Optional[ChipConfig] = None
    resources: List[ResourceDecl] = field(default_factory=list)
    statements: List[BiocodeStatement] = field(default_factory=list)
    constraints: List[Dict] = field(default_factory=list)
    
    def set_chip(self, name: str, width: int, height: int):
        """设置芯片配置"""
        self.chip = ChipConfig(name, width, height)
    
    def add_resource(self, resource: ResourceDecl):
        """添加资源声明"""
        self.resources.append(resource)
    
    def add_statement(self, statement: BiocodeStatement):
        """添加语句"""
        self.statements.append(statement)
    
    def add_constraint(self, constraint: Dict):
        """添加约束"""
        self.constraints.append(constraint)
    
    def get_all_statements(self) -> List[BiocodeStatement]:
        """获取所有语句 (包括嵌套)"""
        all_statements = []
        
        def collect(statements: List[BiocodeStatement]):
            for stmt in statements:
                all_statements.append(stmt)
                collect(stmt.children)
        
        collect(self.statements)
        return all_statements
    
    def get_primitive_operations(self) -> List[BiocodeStatement]:
        """获取所有基本操作"""
        return [s for s in self.get_all_statements() if s.is_primitive()]
    
    def get_droplet_names(self) -> List[str]:
        """获取所有液滴名称"""
        droplets = []
        for resource in self.resources:
            if resource.resource_type == "droplet":
                droplets.append(resource.name)
        return droplets
    
    def to_biocode(self) -> str:
        """
        转换回Biocode字符串
        
        Returns:
            Biocode代码
        """
        lines = []
        
        # 芯片声明
        if self.chip:
            lines.append(str(self.chip))
            lines.append("")
        
        # 资源声明
        for resource in self.resources:
            if resource.resource_type == "region":
                lines.append(f"region {resource.name} = {resource.params.get('location', '')}")
            elif resource.resource_type == "module":
                loc = resource.params.get('location', '')
                lines.append(f"module {resource.name} = {resource.params.get('type', '')} at {loc}")
            elif resource.resource_type == "droplet":
                loc = resource.params.get('location', '')
                lines.append(f"droplet {resource.name} = create({loc})")
        
        if self.resources:
            lines.append("")
        
        # 语句
        for stmt in self.statements:
            lines.extend(self._statement_to_biocode(stmt, 0))
        
        return "\n".join(lines)
    
    def _statement_to_biocode(self, stmt: BiocodeStatement, indent: int) -> List[str]:
        """
        将语句转换为Biocode
        
        Args:
            stmt: 语句
            indent: 缩进级别
            
        Returns:
            代码行列表
        """
        lines = []
        prefix = "    " * indent
        
        if stmt.type == StatementType.PRIMITIVE:
            # 基本操作
            op_type = stmt.subtype.value if isinstance(stmt.subtype, PrimitiveType) else stmt.subtype
            params = stmt.params
            
            if op_type == "create":
                loc = params.get('location', '(0, 0)')
                lines.append(f"{prefix}create({loc})")
            elif op_type == "move":
                droplet = params.get('droplet', 'd')
                loc = params.get('location', '(0, 0)')
                lines.append(f"{prefix}move({droplet}, {loc})")
            elif op_type == "heat":
                droplet = params.get('droplet', 'd')
                temp = params.get('temperature', '25°C')
                duration = params.get('duration', '1s')
                lines.append(f"{prefix}heat({droplet}, {temp}, {duration})")
            elif op_type == "mix":
                droplet = params.get('droplet', 'd')
                duration = params.get('duration', '1s')
                lines.append(f"{prefix}mix({droplet}, {duration})")
            elif op_type == "sense":
                droplet = params.get('droplet', 'd')
                sense_type = params.get('type', 'fluorescence')
                lines.append(f"{prefix}sense({droplet}, {sense_type})")
            else:
                # 通用格式
                param_str = ", ".join(str(v) for v in params.values())
                lines.append(f"{prefix}{op_type}({param_str})")
        
        elif stmt.type == StatementType.COMPOUND:
            # 复合结构
            block_type = stmt.subtype.value if isinstance(stmt.subtype, CompoundType) else stmt.subtype
            
            if block_type == "seq":
                lines.append(f"{prefix}seq {{")
                for child in stmt.children:
                    lines.extend(self._statement_to_biocode(child, indent + 1))
                lines.append(f"{prefix}}}")
            
            elif block_type == "par":
                lines.append(f"{prefix}par {{")
                for child in stmt.children:
                    lines.extend(self._statement_to_biocode(child, indent + 1))
                lines.append(f"{prefix}}}")
            
            elif block_type == "repeat":
                count = stmt.params.get('count', 1)
                lines.append(f"{prefix}repeat({count}) {{")
                for child in stmt.children:
                    lines.extend(self._statement_to_biocode(child, indent + 1))
                lines.append(f"{prefix}}}")
        
        return lines
    
    def __repr__(self):
        return f"BiocodeProgram(chip={self.chip.name if self.chip else None}, " \
               f"resources={len(self.resources)}, statements={len(self.statements)})"
