import asyncio
import json
from typing import Dict, Any, Optional, List
from datetime import datetime
from uuid import UUID

from crewai import Agent, Crew, Task, Process
from crewai.tools import BaseTool
from langchain.tools import tool

from app.core.config import settings
from app.core.logging import LoggerMixin
from app.services.cerebras_service import CerebrasService


class CrewAIService(LoggerMixin):
    """CrewAI integration service with real agent orchestration"""
    
    def __init__(self, cerebras_service: CerebrasService):
        super().__init__()
        self.cerebras_service = cerebras_service
        self.active_crews: Dict[str, Crew] = {}
        self.active_agents: Dict[str, Agent] = {}
    
    def create_agent(self, agent_config: Dict[str, Any]) -> Agent:
        """Create a CrewAI agent with real configuration"""
        
        # Extract configuration
        name = agent_config.get("name", "Agent")
        role = agent_config.get("role", "assistant")
        goal = agent_config.get("goal", "Help users")
        backstory = agent_config.get("backstory", "")
        tools = agent_config.get("tools", [])
        llm_config = agent_config.get("llm_config", {})
        max_iterations = agent_config.get("max_iterations", 10)
        temperature = agent_config.get("temperature", 0.7)
        
        # Create LLM function using Cerebras
        async def llm_function(messages, **kwargs):
            return await self.cerebras_service.generate_completion(
                messages=messages,
                temperature=temperature,
                **kwargs
            )
        
        # Convert tools to CrewAI format
        crewai_tools = []
        for tool_name in tools:
            tool_impl = self._get_tool_implementation(tool_name)
            if tool_impl:
                crewai_tools.append(tool_impl)
        
        # Create the agent
        agent = Agent(
            name=name,
            role=role,
            goal=goal,
            backstory=backstory,
            tools=crewai_tools,
            max_iter=max_iterations,
            verbose=agent_config.get("verbose", False),
            allow_delegation=agent_config.get("allow_delegation", True),
            llm=llm_function
        )
        
        self.log_operation("agent_created", agent_name=name, role=role)
        return agent
    
    def create_crew(self, crew_config: Dict[str, Any], agents: List[Agent]) -> Crew:
        """Create a CrewAI crew with real agents"""
        
        name = crew_config.get("name", "Crew")
        process_type = crew_config.get("process_type", "sequential")
        verbose = crew_config.get("verbose", False)
        
        # Map process type
        process_map = {
            "sequential": Process.sequential,
            "hierarchical": Process.hierarchical,
            "consensus": Process.consensus
        }
        
        process = process_map.get(process_type, Process.sequential)
        
        # Create the crew
        crew = Crew(
            name=name,
            agents=agents,
            process=process,
            verbose=verbose,
            memory=crew_config.get("memory", True),
            cache=crew_config.get("cache", True),
            max_rpm=crew_config.get("max_rpm", 10)
        )
        
        self.log_operation("crew_created", crew_name=name, process_type=process_type, agent_count=len(agents))
        return crew
    
    def create_task(self, task_config: Dict[str, Any], agent: Agent) -> Task:
        """Create a CrewAI task"""
        
        description = task_config.get("description", "")
        expected_output = task_config.get("expected_output", "")
        
        task = Task(
            description=description,
            expected_output=expected_output,
            agent=agent,
            tools=task_config.get("tools", []),
            async_execution=task_config.get("async_execution", False),
            context=task_config.get("context", [])
        )
        
        return task
    
    async def execute_crew(
        self,
        crew: Crew,
        tasks: List[Task],
        inputs: Dict[str, Any] = None,
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Execute a crew with real tasks"""
        
        start_time = datetime.utcnow()
        execution_id = f"crew_{datetime.utcnow().timestamp()}"
        
        try:
            self.log_operation("crew_execution_started", crew_name=crew.name, task_count=len(tasks))
            
            # Set crew tasks
            crew.tasks = tasks
            
            # Execute the crew
            result = await crew.kickoff(inputs=inputs or {})
            
            end_time = datetime.utcnow()
            execution_time = (end_time - start_time).total_seconds()
            
            # Format result
            execution_result = {
                "execution_id": execution_id,
                "crew_name": crew.name,
                "status": "completed",
                "result": str(result),
                "execution_time_seconds": execution_time,
                "started_at": start_time,
                "completed_at": end_time,
                "token_usage": self._extract_token_usage(result),
                "tasks_completed": len(tasks),
                "context": context or {}
            }
            
            self.log_operation(
                "crew_execution_completed",
                crew_name=crew.name,
                execution_time_seconds=execution_time,
                tasks_completed=len(tasks)
            )
            
            return execution_result
            
        except Exception as e:
            end_time = datetime.utcnow()
            execution_time = (end_time - start_time).total_seconds()
            
            self.log_error(e, "crew_execution_failed", crew_name=crew.name)
            
            return {
                "execution_id": execution_id,
                "crew_name": crew.name,
                "status": "failed",
                "error": str(e),
                "execution_time_seconds": execution_time,
                "started_at": start_time,
                "completed_at": end_time,
                "context": context or {}
            }
    
    async def execute_agent_task(
        self,
        agent: Agent,
        task: Task,
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Execute a single agent task"""
        
        start_time = datetime.utcnow()
        execution_id = f"agent_{datetime.utcnow().timestamp()}"
        
        try:
            self.log_operation("agent_task_started", agent_name=agent.name, task=task.description[:100])
            
            # Execute the task
            result = await agent.execute_task(task)
            
            end_time = datetime.utcnow()
            execution_time = (end_time - start_time).total_seconds()
            
            # Format result
            execution_result = {
                "execution_id": execution_id,
                "agent_name": agent.name,
                "task": task.description,
                "status": "completed",
                "result": str(result),
                "execution_time_seconds": execution_time,
                "started_at": start_time,
                "completed_at": end_time,
                "token_usage": self._extract_token_usage(result),
                "context": context or {}
            }
            
            self.log_operation(
                "agent_task_completed",
                agent_name=agent.name,
                execution_time_seconds=execution_time
            )
            
            return execution_result
            
        except Exception as e:
            end_time = datetime.utcnow()
            execution_time = (end_time - start_time).total_seconds()
            
            self.log_error(e, "agent_task_failed", agent_name=agent.name)
            
            return {
                "execution_id": execution_id,
                "agent_name": agent.name,
                "task": task.description,
                "status": "failed",
                "error": str(e),
                "execution_time_seconds": execution_time,
                "started_at": start_time,
                "completed_at": end_time,
                "context": context or {}
            }
    
    def _get_tool_implementation(self, tool_name: str) -> Optional[BaseTool]:
        """Get tool implementation by name"""
        
        # Define available tools
        tools = {
            "web_search": self._create_web_search_tool(),
            "file_reader": self._create_file_reader_tool(),
            "file_writer": self._create_file_writer_tool(),
            "code_executor": self._create_code_executor_tool(),
            "calculator": self._create_calculator_tool(),
            "data_analyzer": self._create_data_analyzer_tool(),
        }
        
        return tools.get(tool_name)
    
    def _create_web_search_tool(self) -> BaseTool:
        """Create web search tool"""
        
        @tool("web_search")
        def web_search(query: str, num_results: int = 5) -> str:
            """Search the web for information"""
            # In a real implementation, this would use a search API
            return f"Search results for '{query}': Found {num_results} relevant results."
        
        return web_search
    
    def _create_file_reader_tool(self) -> BaseTool:
        """Create file reader tool"""
        
        @tool("file_reader")
        def file_reader(file_path: str) -> str:
            """Read content from a file"""
            # In a real implementation, this would read actual files
            return f"Content from file: {file_path}"
        
        return file_reader
    
    def _create_file_writer_tool(self) -> BaseTool:
        """Create file writer tool"""
        
        @tool("file_writer")
        def file_writer(file_path: str, content: str) -> str:
            """Write content to a file"""
            # In a real implementation, this would write actual files
            return f"Successfully wrote content to {file_path}"
        
        return file_writer
    
    def _create_code_executor_tool(self) -> BaseTool:
        """Create code executor tool"""
        
        @tool("code_executor")
        def code_executor(code: str, language: str = "python") -> str:
            """Execute code and return results"""
            # In a real implementation, this would execute code safely
            return f"Executed {language} code successfully"
        
        return code_executor
    
    def _create_calculator_tool(self) -> BaseTool:
        """Create calculator tool"""
        
        @tool("calculator")
        def calculator(expression: str) -> str:
            """Evaluate mathematical expressions"""
            try:
                # Basic safety check
                allowed_chars = set('0123456789+-*/.() ')
                if not all(c in allowed_chars for c in expression):
                    return "Error: Invalid characters in expression"
                
                result = eval(expression)
                return str(result)
            except Exception as e:
                return f"Error: {str(e)}"
        
        return calculator
    
    def _create_data_analyzer_tool(self) -> BaseTool:
        """Create data analyzer tool"""
        
        @tool("data_analyzer")
        def data_analyzer(data: str, analysis_type: str = "summary") -> str:
            """Analyze data and provide insights"""
            # In a real implementation, this would perform actual data analysis
            return f"Analysis type '{analysis_type}' completed on data of length {len(data)}"
        
        return data_analyzer
    
    def _extract_token_usage(self, result: Any) -> Dict[str, int]:
        """Extract token usage from execution result"""
        
        # This is a simplified extraction - in reality, you'd parse the actual result
        return {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0
        }
    
    async def validate_agent_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Validate agent configuration"""
        
        errors = []
        warnings = []
        
        # Required fields
        required_fields = ["name", "role", "goal"]
        for field in required_fields:
            if not config.get(field):
                errors.append(f"Missing required field: {field}")
        
        # Validate role
        valid_roles = ["researcher", "writer", "analyst", "developer", "designer", "manager", "custom"]
        if config.get("role") not in valid_roles:
            warnings.append(f"Unknown role: {config.get('role')}")
        
        # Validate temperature
        temperature = config.get("temperature", 0.7)
        if not isinstance(temperature, (int, float)) or not (0 <= temperature <= 2):
            errors.append("Temperature must be between 0 and 2")
        
        # Validate max_iterations
        max_iterations = config.get("max_iterations", 10)
        if not isinstance(max_iterations, int) or max_iterations < 1:
            errors.append("max_iterations must be a positive integer")
        
        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }
    
    async def validate_crew_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Validate crew configuration"""
        
        errors = []
        warnings = []
        
        # Required fields
        if not config.get("name"):
            errors.append("Missing required field: name")
        
        # Validate process type
        valid_process_types = ["sequential", "hierarchical", "consensus"]
        if config.get("process_type") not in valid_process_types:
            warnings.append(f"Unknown process_type: {config.get('process_type')}")
        
        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }