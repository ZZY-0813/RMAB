# Phase 2 Implementation Summary - Three-Layer Agent Architecture with Self-Correction Loops

## Implementation Overview

Phase 2 implements a workflow system based on a three-layer agent architecture, including self-correction loop mechanisms and a context management system.

## Core Components

### 1. Context Management System (src/models/context.py)

#### Layer Enum - Three-Layer Architecture
```python
class Layer(Enum):
    PLANNING = "planning"       # Planning: requirement analysis + knowledge retrieval
    EXECUTION = "execution"     # Execution: code generation + syntax correction
    VERIFICATION = "verification"  # Verification: semantic validation + logic checking
```

#### ErrorType Enum - Error Classification
```python
class ErrorType(Enum):
    SYNTAX_ERROR = "syntax_error"           # Syntax error → small loop
    FORMAT_ERROR = "format_error"           # Format error → small loop
    STRUCTURE_ERROR = "structure_error"     # Structure error → small loop
    UNDERSTANDING_MISMATCH = "understanding_mismatch"  # Understanding mismatch → big loop
    BIOLOGIC_INVALID = "biologic_invalid"   # Logic error → big loop
```

#### RoutingRule - Routing Rules
```python
@dataclass
class RoutingRule:
    error_type: ErrorType
    target_layer: Layer           # Error routing target layer
    clear_deeper_layers: bool     # Whether to clear deep layer cache (big loop)
    preserve_attempt_count: bool  # Whether to preserve attempt count (small loop)
```

#### AgentContext - Complete Context State Machine
```python
@dataclass
class AgentContext:
    query: str                    # User query
    current_layer: Layer          # Current layer
    layer_states: Dict[Layer, LayerState]  # Layer states
    routing_table: Dict[ErrorType, RoutingRule]  # Error routing table
    error_history: List[Dict]     # Error history
    
    def enter_layer(self, layer: Layer)
    def exit_layer(self, layer: Layer, success: bool)
    def handle_error(self, error_type: ErrorType) -> Layer
    def get_execution_path(self) -> List[str]
```

### 2. Base Agent (src/agents/base_agent.py)

```python
class BaseAgent(ABC):
    def __init__(self, llm: ChatOpenAI = None, config: Dict = None)
    
    @abstractmethod
    def execute(self, context: AgentContext) -> AgentContext
    
    def _llm_generate(self, prompt: str, temperature: float = 0.1) -> str
    def _parse_biocode(self, code: str) -> List[Dict]
```

### 3. Three-Layer Agent Architecture

#### PlanningLayer (originally RequirementAgent)
```python
class PlanningLayer(BaseAgent):
    """Planning Layer: requirement parsing + knowledge retrieval"""
    def execute(self, context: AgentContext) -> AgentContext
        # 1. Call LLM to extract ODG
        # 2. Retrieve reference protocols
        # 3. Update context
```

#### ExecutionLayer (originally CodeGenAgent)
```python
class ExecutionLayer(BaseAgent):
    """Execution Layer: code generation + syntax correction"""
    MAX_SYNTAX_RETRIES = 3
    
    def execute(self, context: AgentContext) -> AgentContext
        # Code generation with self-correction loop
        for attempt in range(1, MAX_SYNTAX_RETRIES + 1):
            generated_code = self._generate_with_feedback(...)
            if self._syntax_check(generated_code):
                break
            else:
                # Small loop: continue retrying with current attempt count
    
    def _syntax_check(self, code: str) -> Tuple[bool, List[str]]
        # Bracket matching, DAGNAME check, node continuity check
```

#### VerificationLayer (originally VerificationAgent)
```python
class VerificationLayer(BaseAgent):
    """Verification Layer: semantic validation + logic checking"""
    def execute(self, context: AgentContext) -> AgentContext
        # 1. Parse Biocode
        # 2. Structure validation (kept in verification layer)
        # 3. Semantic validation (DISPENSE as root, OUTPUT as leaf, etc.)
        # 4. Error classification for routing decisions
```

## Self-Correction Loop Mechanisms

### Small Loop - Same Layer Retry (Execution Layer)

```
Syntax Error → ExecutionLayer Retry
     ↓
attempt 1/3: Generate code → Syntax check (fail)
     ↓
attempt 2/3: Generate code (with error feedback) → Syntax check (fail)
     ↓
attempt 3/3: Generate code (with all error feedback) → Syntax check (success)
     ↓
Pass, enter verification layer
```

**Small Loop Characteristics:**
- Preserve attempt count (3 attempt limit)
- Don't clear downstream cache
- Error feedback included in prompt

### Big Loop - Cross-Layer Fallback

```
Logic Error → PlanningLayer Replanning
     ↓
Clear execution and verification layer cache
     ↓
Re-understand requirement + retrieve knowledge
     ↓
Re-execute full workflow
```

**Big Loop Trigger Conditions:**
- UNDERSTANDING_MISMATCH: Understanding deviation
- BIOLOGIC_INVALID: Biological logic error
- Small loop 3-time failure

## Routing Table Configuration

```python
ROUTING_TABLE = {
    # Small loop: same layer retry
    ErrorType.SYNTAX_ERROR: RoutingRule(
        error_type=ErrorType.SYNTAX_ERROR,
        target_layer=Layer.EXECUTION,
        clear_deeper_layers=False,
        preserve_attempt_count=True
    ),
    ErrorType.FORMAT_ERROR: RoutingRule(..., Layer.EXECUTION, False, True),
    ErrorType.STRUCTURE_ERROR: RoutingRule(..., Layer.EXECUTION, False, True),
    
    # Big loop: fallback to planning layer
    ErrorType.UNDERSTANDING_MISMATCH: RoutingRule(
        error_type=ErrorType.UNDERSTANDING_MISMATCH,
        target_layer=Layer.PLANNING,
        clear_deeper_layers=True,
        preserve_attempt_count=False
    ),
    ErrorType.BIOLOGIC_INVALID: RoutingRule(..., Layer.PLANNING, True, False),
    ErrorType.SEMANTIC_ERROR: RoutingRule(..., Layer.PLANNING, True, False),
}
```

## Workflow State Transitions

```
[INIT]
  ↓
[PLANNING] --success→ [EXECUTION]
  ↑                    ↓
  └────big loop────────┘
       
[EXECUTION] --success→ [VERIFICATION]
  ↑                       ↓
  └─────small loop────────┘
  
[VERIFICATION] --success→ [COMPLETED]
  ↓
[FAILED] (exceed max iterations)
```

## Code Organization

```
src/
├── models/
│   └── context.py              # Context management system (new)
├── agents/
│   ├── base_agent.py           # Base agent class (refactored)
│   ├── planning_layer.py       # Planning layer
│   ├── execution_layer.py      # Execution layer
│   └── verification_layer.py   # Verification layer
└── workflow/
    └── agent_workflow.py       # Workflow orchestration (TODO)
```

## Comparison with Phase 1

| Feature | Phase 1 | Phase 2 |
|---------|---------|---------|
| Architecture | Linear pipeline | Three-layer cyclic architecture |
| Error handling | Direct failure | Self-correction loops |
| State management | None | AgentContext state machine |
| Syntax check | Verification layer | Execution layer (small loop) |
| Routing strategy | Fixed order | Dynamic routing based on error type |

## Next Steps

1. **Workflow Orchestrator**: Implement complete workflow control logic
2. **Error Feedback Prompt**: Optimize LLM correction prompts
3. **Integration Testing**: Verify complete end-to-end flow
4. **Performance Optimization**: Reduce unnecessary LLM calls

## Test Verification

Run Phase 2 basic component test:
```bash
cd rmab-framework
python test_phase2.py
```

Test coverage:
- Layer/ErrorType enum definitions
- AgentContext creation and state management
- Layer transitions and attempt counting
- Error routing rules (big loop/small loop)
- Execution path recording and error history
- Context summary generation
