from time import sleep

from dotflow import DotFlow, action


@action(timeout=3, timeout_mode="process")
def stuck_step():
    while True:
        sleep(1)


def main():
    workflow = DotFlow()

    workflow.task.add(step=stuck_step)
    workflow.start()

    return workflow


if __name__ == "__main__":
    main()
