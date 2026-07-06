from fastapi import FastAPI, APIRouter, Query, HTTPException, status, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime
import traceback

app = FastAPI(
    title="Team Task Manager API",
    description="Hệ thống quản lý công việc nhóm",
    version="1.0.0"
)

tasks_db: List[Dict[str, Any]] = [
    {
        "id": 1,
        "title": "Thiet ke database Shop AI",
        "description": "Xay dung bang va toi uu index",
        "assignee": "QuyDev",
        "priority": 1,
        "status": "todo",
        "created_at": "2026-07-01T09:00:00Z"
    },
    {
        "id": 2,
        "title": "Code bo API Authen",
        "description": "Trien khai filter verify JWT token",
        "assignee": "FixerQ",
        "priority": 2,
        "status": "done",
        "created_at": "2026-07-01T10:00:00Z"
    }
]

class TaskCreateSchema(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=1)
    assignee: str = Field(..., min_length=1)
    priority: int = Field(..., ge=1, le=5)

class TaskStatusUpdateSchema(BaseModel):
    status: str = Field(..., description="todo, in_progress, done")

class DashboardResponse(BaseModel):
    total_tasks: int
    completed_tasks: int
    completion_rate_percentage: float

def get_next_id() -> int:
    if not tasks_db:
        return 1
    return max(task["id"] for task in tasks_db) + 1

def get_current_time() -> str:
    return datetime.utcnow().isoformat() + "Z"

def find_task_by_id(task_id: int) -> Optional[Dict[str, Any]]:
    for task in tasks_db:
        if task["id"] == task_id:
            return task
    return None

def find_task_by_title(title: str) -> Optional[Dict[str, Any]]:
    for task in tasks_db:
        if task["title"].lower() == title.lower():
            return task
    return None

def create_error_response(status_code: int, message: str, error: str, path: str):
    return {
        "statusCode": status_code,
        "message": message,
        "data": None,
        "error": error,
        "timestamp": get_current_time(),
        "path": path
    }

def get_all_tasks_from_db(status: Optional[str] = None) -> List[Dict[str, Any]]:
    if status is None:
        return tasks_db.copy()
    return [task for task in tasks_db if task["status"] == status]

def create_task_in_db(task_data: Dict[str, Any]) -> Dict[str, Any]:
    if find_task_by_title(task_data["title"]):
        raise ValueError("ERR-TASK-01")
    
    new_task = {
        "id": get_next_id(),
        "title": task_data["title"],
        "description": task_data["description"],
        "assignee": task_data["assignee"],
        "priority": task_data["priority"],
        "status": "todo",
        "created_at": get_current_time()
    }
    tasks_db.append(new_task)
    return new_task

def update_task_status_in_db(task_id: int, new_status: str) -> Dict[str, Any]:
    task = find_task_by_id(task_id)
    if not task:
        raise ValueError("ERR-TASK-03")
    
    if task["status"] == "done":
        raise ValueError("ERR-TASK-04")
    
    task["status"] = new_status
    return task

def calculate_team_metrics() -> Tuple[int, int, float]:
    total = len(tasks_db)
    if total == 0:
        return (0, 0, 0.0)
    
    completed = sum(1 for task in tasks_db if task["status"] == "done")
    rate = (completed / total) * 100
    return (total, completed, rate)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=create_error_response(
            status_code=422,
            message="Lỗi: Dữ liệu đầu vào không hợp lệ hoặc sai định dạng quy định!",
            error="ERR-VAL-422: Validation error at Request Body fields constraint layout.",
            path=str(request.url.path)
        )
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    print(f"Unhandled Exception: {traceback.format_exc()}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=create_error_response(
            status_code=500,
            message="Hệ thống xảy ra lỗi nội bộ! Vui lòng thử lại sau.",
            error="ERR-SYS-500: Internal server error. Please contact administrator.",
            path=str(request.url.path)
        )
    )

@app.get("/")
def root():
    return {
        "message": "Team Task Manager API is running!",
        "docs": "/docs"
    }

@app.get("/tasks", status_code=200)
def get_all_tasks(status: Optional[str] = Query(None, description="Lọc theo trạng thái: todo, in_progress, done")):
    tasks = get_all_tasks_from_db(status)
    
    return {
        "statusCode": 200,
        "message": "Lấy danh sách công việc thành công!",
        "data": tasks,
        "error": None,
        "timestamp": get_current_time(),
        "path": "/tasks"
    }

@app.post("/tasks", status_code=201)
def create_task(task_in: TaskCreateSchema):
    try:
        new_task = create_task_in_db(task_in.model_dump())
        
        return {
            "statusCode": 201,
            "message": "Khởi tạo công việc mới thành công!",
            "data": new_task,
            "error": None,
            "timestamp": get_current_time(),
            "path": "/tasks"
        }
        
    except ValueError as e:
        if str(e) == "ERR-TASK-01":
            raise HTTPException(
                status_code=400,
                detail=create_error_response(
                    status_code=400,
                    message="Lỗi: Tiêu đề công việc này đã tồn tại trong nhóm!",
                    error="ERR-TASK-01: Task conflict: Title field duplicates an existing record.",
                    path="/tasks"
                )
            )
        raise

@app.put("/tasks/{task_id}", status_code=200)
def update_task_status(task_id: int, status_in: TaskStatusUpdateSchema):
    try:
        updated_task = update_task_status_in_db(task_id, status_in.status)
        
        return {
            "statusCode": 200,
            "message": "Cập nhật tiến độ công việc thành công!",
            "data": updated_task,
            "error": None,
            "timestamp": get_current_time(),
            "path": f"/tasks/{task_id}"
        }
        
    except ValueError as e:
        if str(e) == "ERR-TASK-03":
            raise HTTPException(
                status_code=404,
                detail=create_error_response(
                    status_code=404,
                    message="Lỗi: Không tìm thấy công việc cần cập nhật!",
                    error="ERR-TASK-03: Task not found with provided ID.",
                    path=f"/tasks/{task_id}"
                )
            )
        elif str(e) == "ERR-TASK-04":
            raise HTTPException(
                status_code=400,
                detail=create_error_response(
                    status_code=400,
                    message="Lỗi: Công việc đã hoàn thành, không thể cập nhật lùi trạng thái!",
                    error="ERR-TASK-04: Cannot update a completed task status.",
                    path=f"/tasks/{task_id}"
                )
            )
        raise

@app.get("/tasks/analytics/dashboard", status_code=200)
def get_dashboard_analytics():
    total_tasks, completed_tasks, completion_rate = calculate_team_metrics()
    
    return {
        "statusCode": 200,
        "message": "Lấy số liệu thống kê hiệu suất nhóm thành công!",
        "data": {
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "completion_rate_percentage": completion_rate
        },
        "error": None,
        "timestamp": get_current_time(),
        "path": "/tasks/analytics/dashboard"
    }