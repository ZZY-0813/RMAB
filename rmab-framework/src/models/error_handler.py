"""
通用错误处理框架

将验证错误转换为DAG修正操作
"""

from typing import List, Dict, Optional, Callable, Any
from dataclasses import dataclass
from enum import Enum, auto
import re


class FixActionType(Enum):
    """修正操作类型"""
    ADD_NODE = auto()           # 添加节点
    REMOVE_NODE = auto()        # 删除节点
    ADD_EDGE = auto()           # 添加边
    REMOVE_EDGE = auto()        # 删除边
    MODIFY_NODE = auto()        # 修改节点属性
    ADD_INPUTS = auto()         # 为节点添加输入（通用）
    ADD_OUTPUTS = auto()        # 为节点添加输出（通用）
    REORDER = auto()            # 重新排序


@dataclass
class FixAction:
    """修正操作"""
    action_type: FixActionType
    target_node_id: Optional[int] = None
    node_type: Optional[str] = None
    params: Dict[str, Any] = None
    description: str = ""

    def __post_init__(self):
        if self.params is None:
            self.params = {}


class ErrorParser:
    """
    错误解析器

    从验证错误消息中提取结构化信息
    """

    # 错误模式定义 (regex -> 提取的参数)
    ERROR_PATTERNS = {
        'missing_input': {
            'pattern': r'no input.*nodes|dispense.*missing',
            'extract': lambda m: {'issue': 'missing_root', 'node_type': 'DISPENSE'}
        },
        'missing_output': {
            'pattern': r'no output|missing output',
            'extract': lambda m: {'issue': 'missing_leaf', 'node_type': 'OUTPUT'}
        },
        'insufficient_inputs': {
            'pattern': r'(\w+).*node\s+(\d+).*should have at least (\d+) inputs?',
            'extract': lambda m: {
                'node_type': m.group(1).upper(),
                'node_id': int(m.group(2)),
                'required': int(m.group(3)),
                'issue': 'insufficient_inputs'
            }
        },
        'need_diluent': {
            'pattern': r'dilute.*input|need diluent|diluent required',
            'extract': lambda m: {
                'issue': 'need_diluent',
                'node_type': 'DILUTE'
            }
        },
        'insufficient_outputs': {
            'pattern': r'(\w+).*node\s+(\d+).*should have.*(\d+) outputs?',
            'extract': lambda m: {
                'node_type': m.group(1).upper(),
                'node_id': int(m.group(2)),
                'required': int(m.group(3)),
                'issue': 'insufficient_outputs'
            }
        },
        'wrong_predecessors': {
            'pattern': r'(\w+).*node\s+(\d+).*should not have predecessors',
            'extract': lambda m: {
                'node_type': m.group(1).upper(),
                'node_id': int(m.group(2)),
                'issue': 'remove_predecessors'
            }
        },
        'wrong_successors': {
            'pattern': r'(\w+).*node\s+(\d+).*should not have successors',
            'extract': lambda m: {
                'node_type': m.group(1).upper(),
                'node_id': int(m.group(2)),
                'issue': 'remove_successors'
            }
        },
    }

    @classmethod
    def parse(cls, error_message: str) -> Optional[Dict]:
        """
        解析错误消息

        Args:
            error_message: 错误消息字符串

        Returns:
            结构化错误信息或None
        """
        msg_lower = error_message.lower()

        for name, config in cls.ERROR_PATTERNS.items():
            match = re.search(config['pattern'], msg_lower)
            if match:
                result = config['extract'](match)
                result['pattern_name'] = name
                result['original_message'] = error_message
                return result

        return None


class ErrorToFixTranslator:
    """
    错误到修正的转换器

    将结构化错误信息转换为修正操作
    """

    # 节点类型到默认参数的映射
    NODE_DEFAULTS = {
        'DISPENSE': {'param1': 'sample', 'param2': '10'},
        'MIX': {'param1': '2', 'param2': '2'},
        'DILUTE': {'param1': '2', 'param2': '1'},
        'SPLIT': {'param1': '1', 'param2': '2'},
        'DETECT': {'param1': '1', 'param2': '5'},
        'OUTPUT': {'param1': 'output', 'param2': ''},
    }

    @classmethod
    def translate(cls, parsed_error: Dict) -> List[FixAction]:
        """
        将解析后的错误转换为修正操作

        Args:
            parsed_error: 错误解析器输出的结构化信息

        Returns:
            修正操作列表
        """
        issue = parsed_error.get('issue')
        actions = []

        if issue == 'need_diluent':
            # 需要稀释液：添加一个稀释液输入节点
            actions.append(FixAction(
                action_type=FixActionType.ADD_NODE,
                node_type='DISPENSE',
                params={'param1': 'diluent', 'param2': '10', 'for_dilute': True},
                description="添加稀释液节点"
            ))

        elif issue == 'missing_root':
            # 缺少输入节点：添加默认DISPENSE
            actions.append(FixAction(
                action_type=FixActionType.ADD_NODE,
                node_type='DISPENSE',
                params=cls.NODE_DEFAULTS['DISPENSE'],
                description="添加默认输入节点"
            ))

        elif issue == 'missing_leaf':
            # 缺少输出节点：添加OUTPUT
            actions.append(FixAction(
                action_type=FixActionType.ADD_NODE,
                node_type='OUTPUT',
                params=cls.NODE_DEFAULTS['OUTPUT'],
                description="添加输出节点"
            ))
            actions.append(FixAction(
                action_type=FixActionType.ADD_EDGE,
                params={'connect_to_leaf': True},
                description="连接最后操作到输出"
            ))

        elif issue == 'insufficient_inputs':
            # 输入不足：计算需要添加多少个
            required = parsed_error.get('required', 2)
            node_id = parsed_error.get('node_id')

            # 添加所需的输入节点
            for i in range(required):
                actions.append(FixAction(
                    action_type=FixActionType.ADD_NODE,
                    node_type='DISPENSE',
                    params={
                        **cls.NODE_DEFAULTS['DISPENSE'],
                        'param1': f"reagent{i+1}",
                        'connect_to': node_id  # 连接到目标节点
                    },
                    description=f"为节点{node_id}添加输入源{i+1}"
                ))

        elif issue == 'remove_predecessors':
            # 不应有入边：删除指向该节点的边
            node_id = parsed_error.get('node_id')
            actions.append(FixAction(
                action_type=FixActionType.REMOVE_EDGE,
                target_node_id=node_id,
                params={'remove_incoming': True},
                description=f"删除指向节点{node_id}的边"
            ))

        elif issue == 'remove_successors':
            # 不应有出边：删除从该节点出发的边
            node_id = parsed_error.get('node_id')
            actions.append(FixAction(
                action_type=FixActionType.REMOVE_EDGE,
                target_node_id=node_id,
                params={'remove_outgoing': True},
                description=f"删除从节点{node_id}出发的边"
            ))

        return actions


class ErrorDrivenDAGFixer:
    """
    错误驱动的DAG修正器

    主入口：提供统一的错误处理接口
    """

    def __init__(self):
        self.parser = ErrorParser()
        self.translator = ErrorToFixTranslator()

    def analyze_errors(self, errors: List[Dict]) -> List[FixAction]:
        """
        分析错误列表，生成修正操作

        Args:
            errors: 验证错误列表

        Returns:
            所有修正操作的列表
        """
        all_actions = []

        for error in errors:
            msg = error.get('message', '')
            parsed = self.parser.parse(msg)

            if parsed:
                actions = self.translator.translate(parsed)
                all_actions.extend(actions)
            else:
                # 无法解析的错误，添加通用提示
                all_actions.append(FixAction(
                    action_type=FixActionType.MODIFY_NODE,
                    params={'generic_fix': True, 'error_msg': msg},
                    description=f"通用修正: {msg[:50]}"
                ))

        return all_actions

    def generate_prompt_instructions(self, errors: List[Dict]) -> str:
        """
        生成给LLM的修正指令

        Args:
            errors: 验证错误列表

        Returns:
            用于提示词的修正指令文本
        """
        actions = self.analyze_errors(errors)

        if not actions:
            return ""

        instructions = ["\n【基于验证错误的自动修正建议】\n"]

        for i, action in enumerate(actions, 1):
            if action.action_type == FixActionType.ADD_NODE:
                node_type = action.node_type
                params = action.params
                if 'connect_to' in params:
                    instructions.append(
                        f"{i}. 添加一个{node_type}节点（参数: {params.get('param1', 'sample')}）"
                        f"，并连接到节点{params['connect_to']}"
                    )
                else:
                    instructions.append(
                        f"{i}. 添加一个{node_type}节点作为{'输入' if node_type == 'DISPENSE' else '输出'}"
                    )

            elif action.action_type == FixActionType.REMOVE_EDGE:
                if action.params.get('remove_incoming'):
                    instructions.append(
                        f"{i}. 删除所有指向节点{action.target_node_id}的边（该节点不应有输入）"
                    )
                elif action.params.get('remove_outgoing'):
                    instructions.append(
                        f"{i}. 删除所有从节点{action.target_node_id}出发的边（该节点不应有输出）"
                    )

            elif action.action_type == FixActionType.MODIFY_NODE:
                if action.params.get('generic_fix'):
                    instructions.append(f"{i}. 修正以下问题: {action.params.get('error_msg', '')}")

        instructions.append("\n请按照以上建议修改DAG。\n")

        return "\n".join(instructions)


def demo():
    """演示用法"""
    fixer = ErrorDrivenDAGFixer()

    # 示例错误
    errors = [
        {"message": "MIX node 1 should have at least 2 inputs"},
        {"message": "DAG has no input (DISPENSE) nodes"},
        {"message": "DISPENSE node 5 should not have predecessors"},
    ]

    print("=== 错误分析 ===")
    for error in errors:
        msg = error['message']
        parsed = fixer.parser.parse(msg)
        print(f"\n错误: {msg}")
        print(f"解析结果: {parsed}")

        if parsed:
            actions = fixer.translator.translate(parsed)
            print(f"修正操作:")
            for action in actions:
                print(f"  - {action.action_type.name}: {action.description}")

    print("\n=== LLM提示词 ===")
    prompt = fixer.generate_prompt_instructions(errors)
    print(prompt)


if __name__ == "__main__":
    demo()
