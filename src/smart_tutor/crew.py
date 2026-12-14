
import os
from dotenv import load_dotenv

from crewai import Agent, Crew, Process, Task, LLM
from crewai.project import CrewBase, agent, crew, task


load_dotenv()


@CrewBase
class SmartTutor:

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    @agent
    def tutor(self) -> Agent:

        gemini_llm = LLM(
            model="gemini/gemini-3.5-flash-lite",
            api_key=os.getenv("GEMINI_API_KEY")
        )   

        return Agent(
            config=self.agents_config["tutor"],
            llm=gemini_llm
        )

    @task
    def answer_question(self) -> Task:

        return Task(
            config=self.tasks_config["answer_question"]
        )

    @crew
    def crew(self) -> Crew:

        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=False
        )
