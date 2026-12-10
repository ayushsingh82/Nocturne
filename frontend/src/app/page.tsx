import { Console } from "@/components/Console";
import { Hero } from "@/components/Hero";
import { Footer, ProjectSections } from "@/components/Project";

export default function Page() {
  return <Console hero={<Hero />} project={<ProjectSections />} footer={<Footer />} />;
}
