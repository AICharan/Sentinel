import React from "react";

type State = { hasError: boolean; message: string };

export class ErrorBoundary extends React.Component<React.PropsWithChildren, State> {
  state: State = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message };
  }

  render() {
    if (this.state.hasError) {
      return <div className="rounded-3xl border border-rose-500/40 bg-rose-950/40 p-6 text-rose-100">Panel error: {this.state.message}</div>;
    }
    return this.props.children;
  }
}
