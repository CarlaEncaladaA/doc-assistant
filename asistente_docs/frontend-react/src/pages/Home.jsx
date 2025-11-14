import UploadDocument from "../components/UploadDocument";
import QueryBox from "../components/QueryBox";
import DocumentsList from "../components/DocumentsList";

export default function Home() {
    return (
        <main className="p-6 max-w-4xl mx-auto">
            <UploadDocument />
            <QueryBox />
            <DocumentsList />
        </main>
    );
}
