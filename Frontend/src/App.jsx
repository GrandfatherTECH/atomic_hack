import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import HomePage from './pages/HomePage';
import ProjectPage from './pages/ProjectPage';
import SettingsPage from './pages/SettingsPage';
import StructurePage from './pages/StructurePage';
import SlidesPage from './pages/SlidesPage';
import ExportPage from './pages/ExportPage';
import './App.css';

function App() {
  return (
    <Router>
      <Routes>
        {/* Home page without layout */}
        <Route path="/" element={<HomePage />} />

        {/* All project routes with layout */}
        <Route
          path="/project/:projectId"
          element={
            <Layout>
              <ProjectPage />
            </Layout>
          }
        />
        <Route
          path="/project/:projectId/settings"
          element={
            <Layout>
              <SettingsPage />
            </Layout>
          }
        />
        <Route
          path="/project/:projectId/structure"
          element={
            <Layout>
              <StructurePage />
            </Layout>
          }
        />
        <Route
          path="/project/:projectId/slides"
          element={
            <Layout>
              <SlidesPage />
            </Layout>
          }
        />
        <Route
          path="/project/:projectId/export"
          element={
            <Layout>
              <ExportPage />
            </Layout>
          }
        />

        {/* Catch all - redirect to home */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Router>
  );
}

export default App;
