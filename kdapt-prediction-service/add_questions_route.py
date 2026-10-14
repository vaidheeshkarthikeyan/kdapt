#!/usr/bin/env python3
import os
"""
Add questions analysis route to the UI server
"""

# Read the current server.py file
with open('/app/src/server.py', 'r') as f:
    content = f.read()

# Add the questions route
questions_route = '''
    @self.app.get("/questions")
    async def questions_page():
        """Serve the questions analysis interface"""
        with open('/app/simple_questions_ui.html', 'r') as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)

    @self.app.get("/api/questions/original")
    async def get_original_questions():
        """Get original questions from Wren-UI"""
        try:
            # Connect to database
            conn = await asyncpg.connect(f"postgres://wrenai:{os.environ['DB_PASSWORD']}@postgres-kdapt:5432/kdapt")

            # Get questions
            questions = await conn.fetch("""
                SELECT
                    a.id, a.question, a.sql, a.status, a.created_at,
                    p.name as project_name
                FROM ui.ask a
                LEFT JOIN ui.project p ON a.project_id = p.id
                WHERE a.status = 'completed'
                ORDER BY a.created_at DESC
                LIMIT 20
            """)

            await conn.close()

            return {
                "success": True,
                "questions": [dict(q) for q in questions]
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    @self.app.get("/api/questions/ready")
    async def get_ready_questions():
        """Get preprocessed questions ready for prediction"""
        try:
            # Connect to database
            conn = await asyncpg.connect(f"postgres://wrenai:{os.environ['DB_PASSWORD']}@postgres-kdapt:5432/kdapt")

            # Get preprocessed questions
            questions = await conn.fetch("""
                SELECT
                    pq.*,
                    COUNT(pr.id) as prediction_count
                FROM prediction.preprocessed_questions pq
                LEFT JOIN prediction.prediction_requests pr ON pq.id = pr.question_id
                GROUP BY pq.id
                ORDER BY pq.confidence_score DESC, pq.created_at DESC
            """)

            await conn.close()

            return {
                "success": True,
                "questions": [dict(q) for q in questions]
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    @self.app.post("/api/predictions/create")
    async def create_prediction_api(request_body: dict = {}):
        """Create a new prediction request"""
        try:
            question_id = request_body.get('question_id')
            periods = request_body.get('periods', 30)
            models = request_body.get('models', ['sarima', 'prophet'])

            if not question_id:
                return {"success": False, "error": "question_id required"}

            # Connect to database
            conn = await asyncpg.connect(f"postgres://wrenai:{os.environ['DB_PASSWORD']}@postgres-kdapt:5432/kdapt")

            # Create prediction request
            session_id = f"ui_session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

            request_id = await conn.fetchval("""
                INSERT INTO prediction.prediction_requests (
                    question_id, session_id, prediction_config,
                    custom_parameters, status, started_at
                ) VALUES ($1, $2, $3, $4, 'pending', NOW())
                RETURNING id
            """,
            question_id,
            session_id,
            json.dumps({'models': models, 'periods': periods}),
            json.dumps(request_body)
            )

            await conn.close()

            return {
                "success": True,
                "session_id": session_id,
                "request_id": request_id,
                "message": "Prediction request created successfully"
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
'''

# Add import for HTMLResponse at the top
import_line = "from fastapi.responses import HTMLResponse\n"

# Insert the imports
if "from fastapi.responses import HTMLResponse" not in content:
    # Find the last import line and add after it
    lines = content.split('\n')
    import_index = 0
    for i, line in enumerate(lines):
        if line.startswith('import ') or line.startswith('from '):
            import_index = i

    lines.insert(import_index + 1, "from fastapi.responses import HTMLResponse")
    lines.insert(import_index + 2, "import json")
    lines.insert(import_index + 3, "import asyncpg")
    lines.insert(import_index + 4, "from datetime import datetime")
    content = '\n'.join(lines)

# Find the last route definition and add our routes after it
# Look for the last @self.app line
last_route_index = content.rfind('@self.app.')
if last_route_index != -1:
    # Find the end of this route (next class method or end of class)
    rest_of_content = content[last_route_index:]
    next_method_index = rest_of_content.find('\n    def ')
    if next_method_index == -1:
        next_method_index = rest_of_content.find('\n    async def ')
    if next_method_index == -1:
        # Insert before the end of the class
        insert_index = content.rfind('\n\n    def ') or content.rfind('\n    async def start_server')
        if insert_index == -1:
            insert_index = len(content) - 100  # Near the end
    else:
        insert_index = last_route_index + next_method_index

    # Insert our new routes
    content = content[:insert_index] + questions_route + content[insert_index:]

# Write the updated content
with open('/app/src/server.py', 'w') as f:
    f.write(content)

print("✅ Added questions analysis routes to server.py")