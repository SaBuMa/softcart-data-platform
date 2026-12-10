"""A tiny stand-in for Airflow, so DAG files can be imported and inspected in CI.

It records what each DAG file declares (DAG arguments, tasks, commands, callables,
dependencies) without a scheduler, a database or the real 300 MB package.
"""
import sys
import types


class DAG:
    def __init__(self, dag_id, default_args=None, description=None, schedule=None, catchup=True, **kwargs):
        self.dag_id = dag_id
        self.default_args = default_args or {}
        self.description = description
        self.schedule = schedule
        self.catchup = catchup
        self.tasks = {}


class BaseOperator:
    def __init__(self, task_id, dag, **kwargs):
        if task_id in dag.tasks:
            raise ValueError(f"DuplicateTaskIdFound: {task_id}")
        self.task_id = task_id
        self.dag = dag
        self.downstream = []
        self.owner = dag.default_args.get("owner")
        dag.tasks[task_id] = self

    def __rshift__(self, other):          # a >> b
        self.downstream.append(other)
        return other


class BashOperator(BaseOperator):
    def __init__(self, task_id, bash_command, dag, **kwargs):
        super().__init__(task_id, dag)
        self.bash_command = bash_command


class PythonOperator(BaseOperator):
    def __init__(self, task_id, python_callable, dag, **kwargs):
        super().__init__(task_id, dag)
        self.python_callable = python_callable


def install():
    """Register fake airflow modules: airflow.models, airflow.operators.bash/.python."""
    airflow = types.ModuleType("airflow")
    models = types.ModuleType("airflow.models")
    operators = types.ModuleType("airflow.operators")
    bash = types.ModuleType("airflow.operators.bash")
    python = types.ModuleType("airflow.operators.python")
    models.DAG = DAG
    bash.BashOperator = BashOperator
    python.PythonOperator = PythonOperator
    sys.modules.update({
        "airflow": airflow, "airflow.models": models, "airflow.operators": operators,
        "airflow.operators.bash": bash, "airflow.operators.python": python,
    })
