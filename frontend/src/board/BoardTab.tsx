import { useEffect, useState } from "react";
import { fetchBoard, type Board, type BoardIssue } from "../api";
import { BoardColumn } from "./BoardColumn";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; board: Board };

export function BoardTab({
  onDiscuss,
}: {
  onDiscuss: (issue: BoardIssue) => void;
}) {
  const [state, setState] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    let active = true;
    fetchBoard()
      .then((board) => active && setState({ status: "ready", board }))
      .catch(
        (error: unknown) =>
          active &&
          setState({ status: "error", message: String(error) }),
      );
    return () => {
      active = false;
    };
  }, []);

  if (state.status === "loading") {
    return <p className="p-6 text-sm text-slate-500">Loading board…</p>;
  }
  if (state.status === "error") {
    return (
      <p className="p-6 text-sm text-red-600" role="alert">
        Could not load the board: {state.message}
      </p>
    );
  }
  return (
    <div className="flex gap-4 overflow-x-auto p-6">
      {state.board.columns.map((column) => (
        <BoardColumn key={column.status} column={column} onDiscuss={onDiscuss} />
      ))}
    </div>
  );
}
