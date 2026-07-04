from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence

from sqlalchemy.exc import SQLAlchemyError

from humangate_api.bootstrap import seed_default_templates, seed_development_project
from humangate_api.db.session import SessionLocal
from humangate_core.domain.enums import UnknownActionPolicy
from humangate_core.services.exceptions import ServiceError

if hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="humangate-api")
    subcommands = parser.add_subparsers(dest="command", required=True)

    seed_templates = subcommands.add_parser(
        "seed-templates",
        help="Seed built-in action templates.",
    )
    seed_templates.set_defaults(handler=_seed_templates)

    seed_dev = subcommands.add_parser(
        "seed-dev",
        help="Seed templates, a local owner, a project, domains, and common actions.",
    )
    seed_dev.add_argument("--owner-email", default="admin@localhost")
    seed_dev.add_argument("--owner-password", default="humangate-dev-password")
    seed_dev.add_argument("--project-name", default="HumanGate Local")
    seed_dev.add_argument("--project-slug", default="local")
    seed_dev.add_argument(
        "--domain",
        dest="domains",
        action="append",
        help="Allowed domain. Repeat for multiple domains.",
    )
    seed_dev.add_argument(
        "--action",
        dest="actions",
        action="append",
        help="Action to create. Use action_name or action_name:template_name.",
    )
    seed_dev.add_argument(
        "--unknown-action-policy",
        default=UnknownActionPolicy.auto_create.value,
        choices=[item.value for item in UnknownActionPolicy],
    )
    seed_dev.set_defaults(handler=_seed_dev)
    return parser


async def _seed_templates(_args: argparse.Namespace) -> dict[str, object]:
    async with SessionLocal() as session:
        created = await seed_default_templates(session)
        await session.commit()
    return {"templates_created": created}


async def _seed_dev(args: argparse.Namespace) -> dict[str, object]:
    action_specs = _parse_action_specs(args.actions)
    async with SessionLocal() as session:
        result = await seed_development_project(
            session,
            owner_email=args.owner_email,
            owner_password=args.owner_password,
            project_name=args.project_name,
            project_slug=args.project_slug,
            domains=args.domains,
            actions=action_specs,
            unknown_action_policy=UnknownActionPolicy(args.unknown_action_policy),
        )
        await session.commit()
    return result.to_dict()


def _parse_action_specs(values: Sequence[str] | None) -> list[tuple[str, str]] | None:
    if values is None:
        return None
    specs = []
    for value in values:
        action_name, separator, template_name = value.partition(":")
        if not action_name:
            raise ValueError("Action name cannot be empty.")
        specs.append((action_name, template_name if separator else action_name))
    return specs


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = asyncio.run(args.handler(args))
    except ValueError as exc:
        parser.error(str(exc))
    except ServiceError as exc:
        print(
            json.dumps(
                {
                    "error": {
                        "code": exc.code,
                        "message": exc.message,
                        "details": exc.details,
                    }
                },
                indent=2,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 1
    except SQLAlchemyError as exc:
        print(
            json.dumps(
                {
                    "error": {
                        "code": "database_error",
                        "message": (
                            "Database command failed. Confirm PostgreSQL is running "
                            "and Alembic migrations have been applied."
                        ),
                        "details": {"exception": exc.__class__.__name__},
                    }
                },
                indent=2,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 1

    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
