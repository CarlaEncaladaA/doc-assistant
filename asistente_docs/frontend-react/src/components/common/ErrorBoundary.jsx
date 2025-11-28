// src/components/common/ErrorBoundary.jsx
import React from "react";

export default class ErrorBoundary extends React.Component {
    constructor(props) {
        super(props);
        this.state = { hasError: false, error: null };
    }

    static getDerivedStateFromError(error) {
        return { hasError: true, error };
    }

    componentDidCatch(error, info) {
        console.error("💥 Error en el árbol de React:", error, info);
    }

    handleReset = () => {
        this.setState({ hasError: false, error: null });
        if (this.props.onReset) this.props.onReset();
    };

    render() {
        if (this.state.hasError) {
        return (
            <div className="w-full h-full flex flex-col items-center justify-center gap-4 px-4">
            <h1 className="text-lg font-semibold">
                Ups… algo salió mal en la aplicación
            </h1>
            <p className="text-sm text-center opacity-80">
                Se produjo un error inesperado. Puedes intentar continuar sin
                recargar, o recargar la página.
            </p>
            <div className="flex gap-3">
                <button
                onClick={this.handleReset}
                className="px-4 py-2 rounded-lg border text-sm"
                >
                Volver a intentar
                </button>
                <button
                onClick={() => window.location.reload()}
                className="px-4 py-2 rounded-lg text-sm"
                style={{
                    background: "var(--accent-primary)",
                    color: "white",
                }}
                >
                Recargar
                </button>
            </div>
            </div>
        );
        }

        return this.props.children;
    }
}