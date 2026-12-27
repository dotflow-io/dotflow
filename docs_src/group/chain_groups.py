from dotflow import DotFlow, action


@action
def fetch_users():
    return {"users": [{"id": 1}, {"id": 2}]}


@action
def count_users(previous_context):
    return len(previous_context.storage["users"])


@action
def report(previous_context):
    return f"{previous_context.storage} users"


def main():
    workflow = DotFlow()
    workflow.task.add(step=fetch_users, group_name="extract")
    workflow.task.add(step=count_users, group_name="transform")
    workflow.task.add(step=report, group_name="load")

    workflow.start(chain_groups=True)

    return workflow


if __name__ == "__main__":
    main()
