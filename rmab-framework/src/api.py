"""
RMAB API服务
基于FastAPI
"""

import os
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import uvicorn

from main import RMABFramework


# 全局框架实例
framework: Optional[RMABFramework] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global framework
    # 启动时初始化
    framework = RMABFramework()
    yield
    # 关闭时清理
    framework = None


app = FastAPI(
    title="RMAB API",
    description="DMFB生物芯片自然语言编程接口",
    version="1.0.0",
    lifespan=lifespan
)

# CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============ 数据模型 ============

class GenerateRequest(BaseModel):
    """生成请求"""
    query: str = Field(..., description="自然语言描述", min_length=1)
    max_iterations: int = Field(3, description="最大迭代次数", ge=1, le=10)
    verbose: bool = Field(False, description="是否返回详细信息")


class GenerateResponse(BaseModel):
    """生成响应"""
    success: bool = Field(..., description="是否成功")
    query: str = Field(..., description="原始查询")
    biocode: Optional[str] = Field(None, description="生成的Biocode")
    iterations: int = Field(..., description="迭代次数")
    message: str = Field(..., description="状态消息")
    
    # 可选字段
    verification: Optional[Dict[str, Any]] = Field(None, description="验证结果")
    metrics: Optional[Dict[str, Any]] = Field(None, description="性能指标")
    metadata: Optional[Dict[str, Any]] = Field(None, description="元数据")


class BatchGenerateRequest(BaseModel):
    """批量生成请求"""
    queries: List[str] = Field(..., description="查询列表", min_length=1)
    max_iterations: int = Field(3, description="最大迭代次数", ge=1, le=10)


class BatchGenerateResponse(BaseModel):
    """批量生成响应"""
    results: List[GenerateResponse] = Field(..., description="结果列表")
    total: int = Field(..., description="总数")
    success_count: int = Field(..., description="成功数")


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = Field(..., description="状态")
    service: str = Field(..., description="服务名称")
    version: str = Field(..., description="版本")


# ============ API端点 ============

@app.get("/", response_model=Dict[str, str])
async def root():
    """根路径"""
    return {
        "service": "RMAB API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查"""
    return HealthResponse(
        status="healthy" if framework else "initializing",
        service="RMAB API",
        version="1.0.0"
    )


@app.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest):
    """
    生成Biocode
    
    将自然语言描述转换为可执行的Biocode程序
    
    - **query**: 自然语言描述，如"执行30个PCR循环..."
    - **max_iterations**: 最大迭代次数 (1-10，默认3)
    - **verbose**: 是否返回详细信息
    """
    if framework is None:
        raise HTTPException(status_code=503, detail="Service not ready")
    
    try:
        result = framework.generate(request.query, verbose=False)
        
        response = GenerateResponse(
            success=result["success"],
            query=result["query"],
            biocode=result.get("biocode"),
            iterations=result["iterations"],
            message="生成成功" if result["success"] else "生成失败，请检查输入"
        )
        
        if request.verbose:
            response.verification = result.get("verification")
            response.metadata = result.get("metadata")
            
            if result.get("verification"):
                response.metrics = result["verification"].get("metrics")
        
        return response
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate/batch", response_model=BatchGenerateResponse)
async def batch_generate(request: BatchGenerateRequest):
    """
    批量生成Biocode
    
    批量处理多个自然语言描述
    
    - **queries**: 查询列表
    - **max_iterations**: 最大迭代次数
    """
    if framework is None:
        raise HTTPException(status_code=503, detail="Service not ready")
    
    try:
        results = framework.batch_generate(request.queries)
        
        responses = []
        for result in results:
            responses.append(GenerateResponse(
                success=result["success"],
                query=result["query"],
                biocode=result.get("biocode"),
                iterations=result["iterations"],
                message="生成成功" if result["success"] else "生成失败"
            ))
        
        success_count = sum(1 for r in responses if r.success)
        
        return BatchGenerateResponse(
            results=responses,
            total=len(responses),
            success_count=success_count
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/examples", response_model=List[Dict[str, str]])
async def get_examples():
    """获取示例查询"""
    return [
        {
            "id": "1",
            "description": "PCR扩增",
            "query": "执行30个PCR循环，每个循环包括95°C变性30秒、55°C退火30秒、72°C延伸45秒"
        },
        {
            "id": "2",
            "description": "液滴移动和加热",
            "query": "将样品液滴从(10,10)移动到(30,30)，然后加热到60°C保持5分钟"
        },
        {
            "id": "3",
            "description": "混合和检测",
            "query": "创建两个液滴，混合后在37°C孵育10分钟，然后进行荧光检测"
        },
        {
            "id": "4",
            "description": "ELISA检测",
            "query": "执行ELISA检测: 样品孵育30分钟，洗涤3次，加入检测抗体，显色检测"
        }
    ]


@app.get("/biocode/syntax", response_model=Dict[str, Any])
async def get_biocode_syntax():
    """获取Biocode语法说明"""
    return {
        "primitives": [
            {"name": "create", "syntax": "create((x, y))", "description": "在指定位置创建液滴"},
            {"name": "move", "syntax": "move(droplet, (x, y))", "description": "移动液滴"},
            {"name": "merge", "syntax": "merge(d1, d2, (x, y))", "description": "合并液滴"},
            {"name": "mix", "syntax": "mix(droplet, duration)", "description": "混合液滴"},
            {"name": "heat", "syntax": "heat(droplet, temp, duration)", "description": "加热液滴"},
            {"name": "cool", "syntax": "cool(droplet, temp, duration)", "description": "冷却液滴"},
            {"name": "sense", "syntax": "sense(droplet, type)", "description": "检测液滴"},
            {"name": "image", "syntax": "image(droplet)", "description": "液滴成像"}
        ],
        "compound": [
            {"name": "seq", "syntax": "seq { ... }", "description": "顺序执行"},
            {"name": "par", "syntax": "par { ... }", "description": "并行执行"},
            {"name": "repeat", "syntax": "repeat(n) { ... }", "description": "循环"},
            {"name": "if", "syntax": "if (condition) { ... }", "description": "条件分支"}
        ],
        "declarations": [
            {"name": "chip", "syntax": "chip name { size = (w, h) }", "description": "芯片声明"},
            {"name": "region", "syntax": "region name = (x1,y1):(x2,y2)", "description": "区域声明"},
            {"name": "module", "syntax": "module name = type at (x,y)", "description": "模块声明"},
            {"name": "droplet", "syntax": "droplet name = create(loc)", "description": "液滴声明"}
        ]
    }


# ============ 启动 ============

if __name__ == "__main__":
    # 获取配置
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    
    print(f"Starting RMAB API server on {host}:{port}")
    print(f"API documentation: http://{host}:{port}/docs")
    
    uvicorn.run(app, host=host, port=port)
