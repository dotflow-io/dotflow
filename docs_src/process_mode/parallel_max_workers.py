from dotflow import Config, DotFlow, action


@action(max_concurrency=2)
def write_to_db():
    """Write to database"""


@action
def call_api():
    """Call API"""


def main():
    config = Config(max_concurrency=8)

    workflow = DotFlow(config=config)

    for _ in range(10):
        workflow.task.add(step=write_to_db)
        workflow.task.add(step=call_api)

    workflow.start(mode="parallel", max_workers=4)

    return workflow


if __name__ == "__main__":
    main()
